# Fixed page texts

The page is written in the user's language. These are the fixed texts every page uses, so
pages in the same language read the same. For a language not listed, translate the English
column and keep the meaning. Set `<html lang="…">` to the page language (the cross-reference
pop-up of `assets/xref-snippet.html` picks its own texts from it: `en`, `tr`; others fall back
to English — add a row to its `STRINGS` table to localise it).

| Key | English (`en`) | Türkçe (`tr`) |
|---|---|---|
| title (h1) | `<Topic>: uncommitted code changes` | `<Konu>: commitlenmemiş kod değişiklikleri` |
| title (h1), with `--base` | `<Topic>: changes since <base>` | `<Konu>: <base> sonrasındaki değişiklikler` |
| `<title>` | `<Topic> Code Guide` | `<Konu> Kod Rehberi` |
| file name | `code-guide-<branch>-<YYYYMMDD>.html` | `kod-rehberi-<branch>-<YYYYMMDD>.html` |
| lede, closing sentence | This page shows the code function by function and explains every important line. | Bu sayfa kodu fonksiyon fonksiyon gösteriyor ve her önemli satırı ayrıca açıklıyor. |
| contents rail | Contents | İçindekiler |
| legend aria-label | Code notation | Kod gösterimi |
| legend `+` | `+ code` added line: **+** in front, solid bar on the left | `+ kod` eklenen satır: başında **+**, solda düz çizgi |
| legend `−` | `− code` removed line: **−** in front, dashed bar on the left, struck through | `− kod` silinen satır: başında **−**, solda kesikli çizgi, yazı üstü çizili |
| legend callout | line explained below | altında açıklaması olan satır |
| legend context | Uncoloured lines are unchanged context. Doc comments and long comments inside functions were removed to save space; long lines continue slightly indented on the next line. The code itself is identical to the repository. | Renksiz satırlar değişmemiş bağlamdır. Yer kazanmak için belge yorumları ve fonksiyon içindeki uzun yorumlar çıkarıldı; ekrana sığmayan uzun satırlar alt satırda biraz içeriden devam eder. Kodun kendisi depodakiyle aynı. |
| legend level | Explanation level: **low** (brief) / **medium** / **high** (for complete beginners) | Açıklama düzeyi: **düşük** (kısa) / **orta** / **yüksek** (hiç bilmeyen okur için) |
| section 1 | Why this change? | Neden bu değişiklik? |
| section 2 | A few concepts first | Önce birkaç kavram |
| section 3 | The big picture | Büyük resim |
| reading path (end of section 3) | The files are explained in this order: `a` …, `b` …, `c` … | Dosyalar bu sırayla anlatılıyor: `a` …, `b` …, `c` … |
| tag, new file | new file | yeni dosya |
| tag, changed file | changed | değişti |
| listing head | `line 621, new` / `lines 88–120` | `satır 621, yeni` / `satır 88–120` |
| shortened code | … unchanged code shortened … | … değişmemiş kod kısaltıldı … |
| tests table | Test \| What it proves | Test \| Ne kanıtlıyor? |
| summary table | Not explained line by line — File \| Why \| What changed | Satır satır açıklanmayanlar — Dosya \| Neden \| Ne değişti |
| reasons | deleted · binary · generated / vendored · tests · test helper · renamed only · comments only · whitespace only · data · run record | silindi · ikili dosya · üretilmiş / dış kaynak · testler · test yardımcısı · yalnız adı değişti · yalnız yorum · yalnız boşluk · veri · koşu kaydı |
| recorded result | according to `<file>` | `<file>` kaydına göre |
| scenarios | Scenarios: which lines run, in order? | Senaryolar: hangi satırlar sırayla çalışır? |
| known limits | Known limits | Bilinen sınırlar |
| verification | Verification status | Doğrulama durumu |
| reason not visible | The reason for this change cannot be seen from the code. | Bu değişikliğin nedeni koddan anlaşılamıyor. |
| output question | In which form should the code guide be made? | Kod rehberi hangi biçimde hazırlansın? |
| level question | How detailed should the explanation be? | Açıklama ne kadar ayrıntılı olsun? |
| option medium (default, first) | Medium — every important line explained for a reader new to the code. | Orta — kodu bilmeyen okur için her önemli satır açıklanır. |
| option low | Low — the gist: only the lines that are the change, short notes. | Düşük — özet: yalnız değişikliğin kendisi olan satırlar, kısa notlar. |
| option high | High — for someone with no programming background: more lines, basic terms, worked examples. | Yüksek — programlama bilmeyen okur için: daha çok satır, temel kavramlar, sayılı örnekler. |
| option Artifact | Published as a private page, shared by link. | Özel bir sayfa olarak yayınlanır, bağlantıyla paylaşılır. |
| option HTML | A single .html file opened on this computer. Clicking a function name jumps to its explanation; "Back" in the corner returns to where you were. | Bilgisayarda açılan tek bir .html dosyası. Fonksiyon adlarına tıklayınca açıklamasına gider, köşedeki «Geri dön» ile kaldığın satıra döner. |
