import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import streamlit as st

from deck import SPHERES
from printer import Printer
from storage import (
    build_stats_text,
    create_spread_record,
    delete_record,
    draw_daily_record,
    load_data,
    search_records_data,
)


def _render_record(rec: dict) -> None:
    sphere = rec.get("sphere", "Загальне")
    sphere_meaning = rec.get("sphere_meaning") or rec.get("meaning", "")
    general_meaning = rec.get("meaning", "")

    st.subheader(f"#{rec.get('id', '?')} — {rec.get('card', 'Невідома карта')}")
    st.caption(f"Тип: {rec.get('type', 'Запис')} | Сфера: {sphere}")
    st.write(f"**Питання:** {rec.get('question', '')}")
    st.write(f"**Трактовка ({sphere}):** {sphere_meaning}")
    st.write(f"**Загальне значення:** {general_meaning}")


def page_spreads() -> None:
    st.header("Новий розклад та карта дня")

    col_sphere, _ = st.columns([2, 3])
    with col_sphere:
        sphere = st.selectbox("Сфера", SPHERES, index=0, key="spread_sphere")

    with st.form("spread_form", clear_on_submit=True):
        question = st.text_input("Питання для розкладу")
        submitted = st.form_submit_button("Створити розклад", type="primary")

    if submitted:
        ok, msg, rec = create_spread_record(question, sphere=sphere)
        if not ok or rec is None:
            st.error(msg)
        else:
            st.session_state["last_rec"] = rec
            st.success(f"Додано запис #{rec['id']} — {rec['card']}.")

    st.divider()

    if st.button("Карта дня", key="daily_btn"):
        rec = draw_daily_record(sphere=sphere)
        st.session_state["last_rec"] = rec
        st.success(f"Витягнуто карту дня #{rec['id']} — {rec['card']}.")

    last_rec = st.session_state.get("last_rec")
    if isinstance(last_rec, dict):
        st.divider()
        _render_record(last_rec)


def page_archive() -> None:
    st.header("Архів і керування записами")

    if "filtered_records" not in st.session_state:
        st.session_state["filtered_records"] = None
    if "search_msg" not in st.session_state:
        st.session_state["search_msg"] = ""

    with st.form("search_form"):
        col_q, col_find, col_all = st.columns([4, 1, 1])
        with col_q:
            query = st.text_input(
                "Пошук",
                label_visibility="collapsed",
                placeholder="Ключове слово, карта або сфера...",
            )
        with col_find:
            do_find = st.form_submit_button("Знайти", use_container_width=True)
        with col_all:
            do_all = st.form_submit_button("Усі", use_container_width=True)

    if do_all:
        st.session_state["filtered_records"] = None
        st.session_state["search_msg"] = ""
        st.rerun()

    if do_find:
        ok, err, found = search_records_data(query)
        if not ok:
            st.error(err)
        else:
            st.session_state["filtered_records"] = found
            st.session_state["search_msg"] = (
                f"За запитом '{query.strip()}' нічого не знайдено."
                if not found
                else f"Знайдено записів: {len(found)}."
            )

    if st.session_state["search_msg"]:
        st.info(st.session_state["search_msg"])

    filtered = st.session_state["filtered_records"]
    records = load_data() if filtered is None else filtered

    if not records:
        st.warning("Записів немає.")
        return

    for idx, rec in enumerate(records):
        rec_id = rec.get("id", idx + 1)
        title = f"#{rec_id} | [{rec.get('sphere', 'Загальне')}] {rec.get('card', '')} — {rec.get('question', '')}"
        with st.expander(title, expanded=False):
            _render_record(rec)
            if st.button("Видалити", key=f"del_{rec_id}_{idx}"):
                if delete_record(rec, fallback_index=idx):
                    st.session_state["filtered_records"] = None
                    st.session_state["search_msg"] = f"Запис #{rec_id} видалено."
                    st.rerun()
                else:
                    st.error("Не вдалося видалити запис.")


def page_stats() -> None:
    st.header("Статистика")
    records = load_data()

    if not records:
        st.info("Архів порожній — статистики поки немає.")
        return

    card_counts: dict[str, int] = {}
    sphere_counts: dict[str, int] = {}
    for rec in records:
        c = rec.get("card", "Невідома")
        s = rec.get("sphere", "Загальне")
        card_counts[c] = card_counts.get(c, 0) + 1
        sphere_counts[s] = sphere_counts.get(s, 0) + 1

    top_card = max(card_counts, key=card_counts.get)
    top_sphere = max(sphere_counts, key=sphere_counts.get)

    c1, c2, c3 = st.columns(3)
    c1.metric("Усього записів", len(records))
    c2.metric("Найчастіша карта", f"{top_card} ({card_counts[top_card]})")
    c3.metric("Найактивніша сфера", f"{top_sphere} ({sphere_counts[top_sphere]})")

    st.divider()
    st.code(build_stats_text(records), language="text")


def page_export_pdf() -> None:
    st.header("Експорт у PDF")
    records = load_data()

    filename = st.text_input("Назва PDF-файлу", value="records_report.pdf", key="pdf_filename")
    qr_text = st.text_input(
        "Текст для QR-коду (необов'язково)",
        placeholder="Наприклад: посилання або примітка до звіту",
        key="pdf_qr_text",
    )

    if st.button("Сформувати PDF", type="primary", key="btn_make_pdf"):
        try:
            pdf_path = Printer().generate_pdf(
                records=records,
                filename=filename,
                qr_text=qr_text.strip() or None,
            )
        except Exception as err:
            st.error(f"Помилка створення PDF: {err}")
        else:
            st.success(f"PDF успішно збережено: `{pdf_path}`")
            with open(pdf_path, "rb") as f:
                st.download_button(
                    label="Завантажити PDF-файл",
                    data=f.read(),
                    file_name=pdf_path.name,
                    mime="application/pdf",
                    key="btn_download_pdf",
                )


def main() -> None:
    st.set_page_config(page_title="Розклади та записи", layout="wide")
    pages = [
        st.Page(page_spreads, title="Розклади і карта дня", icon="🃏", default=True),
        st.Page(page_archive, title="Архів і керування", icon="🗂️"),
        st.Page(page_stats, title="Статистика", icon="📊"),
        st.Page(page_export_pdf, title="Експорт у PDF", icon="📄"),
    ]
    st.navigation(pages).run()


if __name__ == "__main__":
    main()