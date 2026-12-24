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

;; Korean AutoCAD font template (romans.shx + whgtxt.shx): OFF by default.
;; Turn it on with (setq pdf2dwg:korean-template T) before PDF2DWG; off again with (setq pdf2dwg:korean-template nil).
;; Set only when not already set, so a value from acaddoc.lsp or the command line survives reloading this file.
(if (not (boundp 'pdf2dwg:korean-template)) (setq pdf2dwg:korean-template nil))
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
                           " --done-file " (pdf2dwg:q done)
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

(princ "\nPDF2DWG loaded. Type PDF2DWG to convert a PDF or image plan.")
(princ)
