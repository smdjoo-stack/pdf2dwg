;;; PDF2DWG - AutoCAD command for the local pdf-to-dwg converter.
;;; UNTESTED: written without access to AutoCAD. See README "AutoCAD users" for a manual test.
;;;
;;; Load: APPLOAD -> select this file (add it to the Startup Suite to load it in every session).
;;;   Full AutoCAD can also load it from acaddoc.lsp: (load "pdf2dwg.lsp").
;;;   AutoCAD LT 2024 and later run AutoLISP; LT reads acadltdoc.lsp instead of acaddoc.lsp.
;;; Requires: install.bat from the package (puts pdf2dwg.bat in %LOCALAPPDATA%\pdf2dwg\app).
;;;
;;; What it does: asks for a PDF/PNG/JPG, runs pdf2dwg.bat into a new folder next to the input,
;;; waits until the converter writes its exit code, then opens the DWG (or the DXF when no DWG
;;; writer is installed). AutoCAD stays busy while the conversion runs (usually under a minute).

(vl-load-com)

;; Korean text style template (malgun.ttf on the Standard and PDF_OCR styles): ON by default here, because this
;; command runs inside AutoCAD. Off with (setq pdf2dwg:korean-template nil) before PDF2DWG.
;; Set only when not already set, so a value from acaddoc.lsp or the command line survives reloading this file.
(if (not (boundp 'pdf2dwg:korean-template)) (setq pdf2dwg:korean-template T))
;; Extra converter options, for example "--paper-scale 100" or "--pdf-backend pymupdf" (optional back end).
(setq pdf2dwg:extra-args "")
;; Longest wait in half-second steps (1200 = 10 minutes).
(setq pdf2dwg:max-steps 1200)

(defun pdf2dwg:q (s) (strcat "\"" s "\""))

(defun pdf2dwg:read-first-line (path / f line)
  (if (setq f (open path "r"))
    (progn (setq line (read-line f)) (close f) line)
  )
)

(defun pdf2dwg:open (path / docs result)
  ;; Opening a DXF through the Documents collection is expected to work but is UNTESTED.
  (setq result (vl-catch-all-apply
                 '(lambda () (vla-activate (vla-open (vla-get-documents (vlax-get-acad-object)) path)))))
  (if (vl-catch-all-error-p result)
    (alert (strcat "Converted, but AutoCAD could not open the file automatically.\nOpen it with OPEN:\n" path))
  )
)

(defun c:PDF2DWG (/ bat src stamp out done log cmdline steps code name dwg dxf old-echo)
  (setq bat (strcat (getenv "LOCALAPPDATA") "\\pdf2dwg\\app\\pdf2dwg.bat"))
  (cond
    ((not (findfile bat))
     (alert (strcat "The PDF-to-DWG converter is not installed.\n"
                    "Run install.bat from the pdf-to-dwg package first.\n\nExpected:\n" bat)))
    ((not (setq src (getfiled "PDF2DWG - select a PDF, PNG or JPG plan" "" "pdf;png;jpg;jpeg" 0)))
     (princ "\nPDF2DWG cancelled."))
    (T
     (setq name  (vl-filename-base src)
           stamp (vl-string-subst "-" "." (rtos (getvar "CDATE") 2 6))
           out   (strcat (vl-filename-directory src) "\\" name "_pdf2dwg_" stamp)
           done  (strcat out "\\pdf2dwg-exit.txt")
           log   (strcat out "\\pdf2dwg-log.txt"))
     (vl-mkdir out)
     ;; cmd /c "<command line>": cmd strips the outer pair of quotes, the inner quotes protect spaces.
     (setq cmdline (strcat "/c \"" (pdf2dwg:q bat) " " (pdf2dwg:q src) " --out-dir " (pdf2dwg:q out)
                           " --done-file " (pdf2dwg:q done) " --allow-unverified-scale"
                           (if pdf2dwg:korean-template " --template korean-autocad" "")
                           " " pdf2dwg:extra-args
                           " > " (pdf2dwg:q log) " 2>&1\""))
     (princ (strcat "\nPDF2DWG: converting into " out " ..."))
     (if (not (startapp "cmd.exe" cmdline))
       (alert "PDF2DWG could not start cmd.exe.")
       (progn
         (setq old-echo (getvar "CMDECHO") steps 0)
         (setvar "CMDECHO" 0)
         (while (and (not (findfile done)) (< steps pdf2dwg:max-steps))
           (command "_.DELAY" 500)
           (setq steps (1+ steps)))
         (setvar "CMDECHO" old-echo)
         (setq code (if (findfile done) (pdf2dwg:read-first-line done)))
         (setq dwg (strcat out "\\" name ".dwg")
               dxf (strcat out "\\" name ".dxf"))
         (cond
           ((null code)
            (alert (strcat "PDF2DWG timed out. The conversion may still be running.\nLog: " log)))
           ((and (= code "0") (findfile dwg)) (pdf2dwg:open dwg))
           ((and (= code "0") (findfile dxf)) (pdf2dwg:open dxf))
           ;; 4 = the scale could not be measured: the drawing was written at an assumed 1:100 sheet scale.
           ((and (= code "4") (or (findfile dwg) (findfile dxf)))
            (pdf2dwg:open (if (findfile dwg) dwg dxf))
            (alert (strcat "The SCALE of this drawing was NOT measured (OCR found no usable dimension).\n"
                           "In the opened drawing type PDF2DWGSCALE, pick two points whose real distance you know\n"
                           "(for example the ends of a dimension line) and type that distance in mm.\nLog: " log)))
           ((findfile dxf)
            (alert (strcat "No DWG was written (exit " code "); opening the DXF.\nLog: " log))
            (pdf2dwg:open dxf))
           (T
            (alert (strcat "PDF2DWG failed (exit " code ").\n"
                           "2 = missing tool or bad option, 3 = run install.bat first.\nLog: " log)))
         )
       )
     )
    )
  )
  (princ)
)

;; PDF2DWGSCALE: scale everything in model space so that two picked points are the typed distance apart.
;; Used after a conversion whose scale could not be measured (exit 4). UNTESTED in AutoCAD.
(defun c:PDF2DWGSCALE (/ p1 p2 len known ss old-echo)
  (setq p1 (getpoint "\nPDF2DWGSCALE - first point of a known distance: "))
  (if p1 (setq p2 (getpoint p1 "\nSecond point: ")))
  (if p2 (setq len (distance p1 p2)))
  (cond
    ((or (null len) (< len 1e-9)) (princ "\nPDF2DWGSCALE cancelled."))
    ((not (setq known (getreal (strcat "\nReal distance between the points in mm (now " (rtos len 2 1) "): "))))
     (princ "\nPDF2DWGSCALE cancelled."))
    ((<= known 0) (princ "\nThe distance must be positive."))
    ((not (setq ss (ssget "_X" (list (cons 410 "Model"))))) (princ "\nModel space is empty."))
    (T
     (setq old-echo (getvar "CMDECHO"))
     (setvar "CMDECHO" 0)
     (command "_.SCALE" ss "" p1 (/ known len))
     (setvar "CMDECHO" old-echo)
     (command "_.ZOOM" "_E")
     (princ (strcat "\nScaled by " (rtos (/ known len) 2 6) " about the first point."))))
  (princ)
)

(princ "\nPDF2DWG loaded. Type PDF2DWG to convert a PDF or image plan (PDF2DWGSCALE fixes an unmeasured scale).")
(princ)
