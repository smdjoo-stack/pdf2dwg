# Room-name word list for OCR correction: sources

The list comes from general sources only. No name was copied from any test drawing or its reference answer key. The converter uses it in `room_name()` in `scripts/pdf2dwg.py`.

## A. Standard Korean Language Dictionary (국립국어원 표준국어대사전)

Each word below is a headword. Checked 2026-12-28. stdict.korean.go.kr redirects to kdict.korean.go.kr, so the kdict URLs were read.

| word | everyday definition (verbatim, first sentence) | URL |
|---|---|---|
| 안방 | 집 안채의 부엌에 딸린 방. | https://kdict.korean.go.kr/standard/search/searchResult.do?searchKeyword=%EC%95%88%EB%B0%A9 |
| 주방 | (주방5, 廚房) 음식을 만들거나 차리는 방. | https://kdict.korean.go.kr/standard/search/searchResult.do?searchKeyword=%EC%A3%BC%EB%B0%A9 |
| 부엌 | 일정한 시설을 갖추어 놓고 음식을 만들고 설거지를 하는 등 식사에 관련된 일을 하는 곳. | https://kdict.korean.go.kr/standard/search/searchResult.do?searchKeyword=%EB%B6%80%EC%97%8C |
| 현관 | 건물의 출입문이나 건물에 붙이어 따로 달아낸 문간. | https://kdict.korean.go.kr/standard/search/searchResult.do?searchKeyword=%ED%98%84%EA%B4%80 |
| 욕실 | 목욕할 수 있도록 시설을 갖춘 방. | https://kdict.korean.go.kr/standard/search/searchResult.do?searchKeyword=%EC%9A%95%EC%8B%A4 |
| 화장실 | 화장하는 데 필요한 설비를 갖추어 놓은 방. | https://kdict.korean.go.kr/standard/search/searchResult.do?searchKeyword=%ED%99%94%EC%9E%A5%EC%8B%A4 |
| 다용도실 | 주택에서, 세탁기 등을 놓거나 그 외 다양한 용도로 사용할 수 있도록 설계되어 있는 방. | https://kdict.korean.go.kr/standard/search/searchResult.do?searchKeyword=%EB%8B%A4%EC%9A%A9%EB%8F%84%EC%8B%A4 |
| 세탁실 | 세탁하기에 알맞게 꾸며 놓은 방. | https://kdict.korean.go.kr/standard/search/searchResult.do?searchKeyword=%EC%84%B8%ED%83%81%EC%8B%A4 |
| 식당 | 건물 안에 식사를 할 수 있게 시설을 갖춘 장소. | https://kdict.korean.go.kr/standard/search/searchResult.do?searchKeyword=%EC%8B%9D%EB%8B%B9 |
| 침실 | 잠을 자는 방. | https://kdict.korean.go.kr/standard/search/searchResult.do?searchKeyword=%EC%B9%A8%EC%8B%A4 |
| 거실 | (거실2, 居室) 거처하는 방. | https://kdict.korean.go.kr/standard/search/searchResult.do?searchKeyword=%EA%B1%B0%EC%8B%A4 |
| 발코니 | 건축물의 외벽에 접하여 부가적으로 설치되는 공간. | https://kdict.korean.go.kr/standard/search/searchResult.do?searchKeyword=%EB%B0%9C%EC%BD%94%EB%8B%88 |
| 창고 | 물건이나 자재를 저장하거나 보관하는 건물. | https://kdict.korean.go.kr/standard/search/searchResult.do?searchKeyword=%EC%B0%BD%EA%B3%A0 |
| 서재 | (서재2, 書齋) 서적을 갖추어 두고 책을 읽거나 글을 쓰는 방. | https://kdict.korean.go.kr/standard/search/searchResult.do?searchKeyword=%EC%84%9C%EC%9E%AC |
| 보일러실 | 보일러가 설치된 공간. | https://kdict.korean.go.kr/standard/search/searchResult.do?searchKeyword=%EB%B3%B4%EC%9D%BC%EB%9F%AC%EC%8B%A4 |
| 다락 | 주로 부엌 위에 이 층처럼 만들어서 물건을 넣어 두는 곳. | https://kdict.korean.go.kr/standard/search/searchResult.do?searchKeyword=%EB%8B%A4%EB%9D%BD |
| 베란다 | 집채에서 툇마루처럼 튀어나오게 하여 벽 없이 지붕을 씌운 부분. | https://kdict.korean.go.kr/standard/search/searchResult.do?searchKeyword=%EB%B2%A0%EB%9E%80%EB%8B%A4 |

**Left out:** 드레스룸. It is not a headword ("드레스룸 찾기 결과 (총 0 개)").

## B. Building Act Enforcement Decree (건축법 시행령)

Read through the korean-law tool: version promulgated 2026-11-10, in force since 2026-11-12.

- **제2조 제14호** (definition of 발코니): 발코니, 거실, 침실, 창고.
- **제46조** (방화구획): 계단실, 복도 (제2항 제3호); 로비 (제2항 제4호); 주차장 (제2항 제6호); 대피공간 (제4항).

## The list used by the converter

안방, 주방, 부엌, 현관, 욕실, 화장실, 다용도실, 세탁실, 식당, 침실, 거실, 발코니, 창고, 서재, 보일러실, 다락, 베란다 (from A), and 계단실, 복도, 로비, 주차장, 대피공간 (from B). That is 22 words.

**Numbered rooms** ("방1", "방-2", "침실3") are handled by a pattern, not by the list.
