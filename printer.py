import os
import tempfile
from datetime import datetime
from pathlib import Path

import pandas as pd
import qrcode
from fpdf import FPDF

from storage import get_data_path, load_data


def _find_cyrillic_font() -> str | None:
    candidates = [
        r"C:\Windows\Fonts\arial.ttf",
        r"C:\Windows\Fonts\calibri.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            return path
    return None


class _TarotPDF(FPDF):
    def __init__(self, font_path: str | None) -> None:
        super().__init__(orientation="P", unit="mm", format="A4")
        self.set_auto_page_break(auto=True, margin=15)
        self._font_family = "Helvetica"
        if font_path:
            self.add_font("AppFont", "", font_path, uni=True)
            self.add_font("AppFont", "B", font_path, uni=True)
            self._font_family = "AppFont"

    @property
    def font_family_name(self) -> str:
        return self._font_family

    def header(self) -> None:
        self.set_font(self._font_family, "B", 14)
        self.set_text_color(30, 41, 59)
        self.cell(0, 8, "Звіт і список записів / завдань", ln=True, align="L")
        self.set_draw_color(148, 163, 184)
        self.line(10, self.get_y(), 200, self.get_y())
        self.ln(4)

    def footer(self) -> None:
        self.set_y(-12)
        self.set_font(self._font_family, "", 9)
        self.set_text_color(100, 116, 139)
        self.cell(0, 8, f"Сторінка {self.page_no()}", align="C")


class Printer:
    def __init__(self, output_dir: str | Path | None = None) -> None:
        base_dir = Path(get_data_path()).resolve().parent
        self.output_dir = Path(output_dir) if output_dir else base_dir / "exports"
        self.font_path = _find_cyrillic_font()

    def _build_dataframe(self, records: list[dict]) -> pd.DataFrame:
        rows = []
        for idx, rec in enumerate(records, start=1):
            status = rec.get("status") or ("Виконано" if rec.get("done") else "Активний")
            rows.append(
                {
                    "ID": rec.get("id", idx),
                    "Тип": rec.get("type", "Запис"),
                    "Сфера": rec.get("sphere", "Загальне"),
                    "Питання / Завдання": rec.get("question", ""),
                    "Карта": rec.get("card", ""),
                    "Статус": status,
                }
            )
        columns = ["ID", "Тип", "Сфера", "Питання / Завдання", "Карта", "Статус"]
        return pd.DataFrame(rows, columns=columns)

    def _make_qr_file(self, payload: str) -> Path:
        qr = qrcode.QRCode(box_size=4, border=2)
        qr.add_data(payload)
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white")
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".png")
        tmp_path = Path(tmp.name)
        tmp.close()
        img.save(tmp_path)
        return tmp_path

    def generate_pdf(
        self,
        records: list[dict] | None = None,
        filename: str = "records_report.pdf",
        qr_text: str | None = None,
    ) -> Path:
        data = load_data() if records is None else records
        self.output_dir.mkdir(parents=True, exist_ok=True)

        clean_name = filename.strip() or "records_report.pdf"
        if not clean_name.lower().endswith(".pdf"):
            clean_name += ".pdf"
        out_path = self.output_dir / clean_name

        df = self._build_dataframe(data)
        pdf = _TarotPDF(self.font_path)
        pdf.add_page()
        fam = pdf.font_family_name

        pdf.set_font(fam, "", 10)
        pdf.set_text_color(51, 65, 85)
        now_str = datetime.now().strftime("%d.%m.%Y %H:%M")
        pdf.cell(0, 6, f"Дата формування: {now_str} | Усього записів: {len(df)}", ln=True)
        pdf.ln(3)

        if df.empty:
            pdf.set_font(fam, "B", 11)
            pdf.cell(0, 10, "Список записів порожній.", ln=True)
        else:
            col_widths = [12, 34, 32, 68, 24, 20]
            headers = list(df.columns)

            pdf.set_fill_color(30, 64, 175)
            pdf.set_text_color(255, 255, 255)
            pdf.set_font(fam, "B", 9)
            for width, title in zip(col_widths, headers):
                pdf.cell(width, 8, title, border=1, align="C", fill=True)
            pdf.ln()

            pdf.set_font(fam, "", 8.5)
            for row_idx, row in df.iterrows():
                if row_idx % 2 == 0:
                    pdf.set_fill_color(248, 250, 252)
                else:
                    pdf.set_fill_color(255, 255, 255)
                pdf.set_text_color(15, 23, 42)

                values = [
                    str(row["ID"]),
                    str(row["Тип"])[:22],
                    str(row["Сфера"])[:20],
                    str(row["Питання / Завдання"])[:45],
                    str(row["Карта"])[:16],
                    str(row["Статус"])[:14],
                ]
                for width, val in zip(col_widths, values):
                    pdf.cell(width, 7, val, border=1, fill=True)
                pdf.ln()

        qr_payload = qr_text or f"RecordsCount:{len(df)}|Generated:{now_str}|File:{out_path.name}"
        qr_path = self._make_qr_file(qr_payload)
        try:
            pdf.ln(6)
            y_pos = pdf.get_y()
            if y_pos > 235:
                pdf.add_page()
                y_pos = pdf.get_y()
            pdf.set_font(fam, "B", 10)
            pdf.set_text_color(30, 41, 59)
            pdf.cell(0, 6, "QR-код звіту:", ln=True)
            pdf.image(str(qr_path), x=10, y=pdf.get_y() + 1, w=32)
            pdf.set_xy(46, pdf.get_y() + 6)
            pdf.set_font(fam, "", 9)
            pdf.multi_cell(0, 5, f"Дані у QR-коді:\n{qr_payload}")
        finally:
            if qr_path.exists():
                qr_path.unlink(missing_ok=True)

        pdf.output(str(out_path))
        return out_path