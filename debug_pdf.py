import pymupdf as fitz

from pathlib import Path


PDF_PATH = Path("input/example.pdf")


def debug_page(page_number):
    pdf = fitz.open(PDF_PATH)

    try:
        page = pdf[page_number - 1]

        print("=" * 80)
        print(f"СТРАНИЦА {page_number}")
        print("=" * 80)

        blocks = page.get_text("dict")["blocks"]

        for block_index, block in enumerate(blocks, 1):

            if "lines" not in block:
                continue

            print(f"\n--- BLOCK {block_index} ---")

            for line_index, line in enumerate(block["lines"], 1):

                print(
                    f"\nLINE {line_index}: "
                    f"bbox={line['bbox']}"
                )

                print(
                    f"Текст строки: "
                    f"{''.join(span['text'] for span in line['spans'])!r}"
                )

                for span_index, span in enumerate(
                    line["spans"],
                    1,
                ):
                    print(f"\n  SPAN {span_index}")

                    print(
                        f"    text     = {span['text']!r}"
                    )

                    print(
                        f"    font     = {span['font']!r}"
                    )

                    print(
                        f"    size     = {span['size']}"
                    )

                    print(
                        f"    flags    = {span['flags']}"
                    )

                    print(
                        f"    bbox     = {span['bbox']}"
                    )

                    print(
                        f"    color    = {span['color']}"
                    )

    finally:
        pdf.close()


if __name__ == "__main__":
    debug_page(13)