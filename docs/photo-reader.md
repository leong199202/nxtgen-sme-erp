# Reading photos of papers

A worker photographs a supplier delivery order on the floor app ("Read a paper"),
checks what was read, fixes it, and the system makes a **draft** stock-in
(Purchase Receipt). Nothing is submitted: the office checks the price and submits.

## Two readers, no AI needed

| Reader | What it is | Needs |
| --- | --- | --- |
| **Built-in** (default) | [RapidOCR](https://github.com/RapidAI/RapidOCR) running the PP-OCR models of [PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR) through ONNX Runtime, on the office PC's CPU | Nothing: no AI, no account, no internet, no GPU |
| AI helper (optional) | Local model or Claude API (SME AI Settings) | An AI helper set up. Reads messy handwriting better |

SME AI Settings > **Who reads photos**: Built-in reader (default), Built-in reader then
AI when unsure, or AI helper only.

Licences (checked 22 Dec 2026): RapidOCR and the PaddleOCR Tamil model are Apache-2.0,
which allows selling a product that includes them. Keep their notices when you ship. Check the
RapidOCR "model licence and attribution" page again before a release, as model files can differ.

## What it reads, and how well (be honest with buyers)

- English, Chinese, Malay: the standard model reads clean printed text well. Tested on a made-up
  printed page: all three read correctly in under a second.
- Tamil: a second model (`ta_PP-OCRv5_rec_mobile`) is fetched when the image is built. A made-up
  printed Tamil line was read correctly on GitHub (job "reader", `scripts/try_photo_reader.py`).
  PaddleOCR states 94.2% on its own printed Tamil test set and says nothing about handwriting.
- **Handwriting is the weak spot.** PaddleOCR's own benchmark for PP-OCRv5 handwriting is only
  about 0.4 to 0.6. That is why: low-confidence writing is shown in red, a person must check every
  draft, and teaching exists. Very bad handwriting may need the AI helper, or may not be readable.
- Numbers matter most, so every number carries a confidence and anything below the setting
  "Mark as doubtful below" (default 0.9) is red.

## Teaching

A person corrects a reading (picking the right item, changing a number, or **Teach the reader**).
The correction is saved as an *SME Handwriting Sample*. After every reading, the saved lessons fix
the result (exact words, and near misses of 4+ letters). This works with either reader and needs no
training run. It fixes words the reader keeps getting wrong; it does not make the model itself better
at a new person's handwriting.

Real model training (fine-tuning the PP-OCR recognizer on a business's own handwriting) needs
cropped line images with the right text, a GPU and a few hundred samples. Not built. To prepare
for it, a later change can store the cropped image with each lesson (private file).

## Fixing problems

See `docs/FIXING.md` (photo reading rows). Missing Tamil model: update the office PC
(`deploy/office-pc/update.sh`) while it has internet.
