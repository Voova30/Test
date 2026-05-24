import streamlit as st
import pandas as pd
import sqlite3
from datetime import date

DB_NAME = "kpi_database.db"


# =========================
# BAZA DE DATE
# =========================

def get_connection():
    return sqlite3.connect(DB_NAME)


def create_tables():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS employees (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            department TEXT,
            position TEXT,
            is_active INTEGER DEFAULT 1
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS monthly_plan (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            month TEXT NOT NULL,
            employee_id INTEGER NOT NULL,
            budget REAL,
            fixed_salary REAL,
            sales_plan REAL,
            notes TEXT,
            FOREIGN KEY(employee_id) REFERENCES employees(id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS receipts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            receipt_date TEXT NOT NULL,
            employee_id INTEGER NOT NULL,
            client_name TEXT,
            document_number TEXT,
            amount REAL,
            status TEXT,
            comment TEXT,
            FOREIGN KEY(employee_id) REFERENCES employees(id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS kpi_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            month TEXT NOT NULL,
            employee_id INTEGER NOT NULL,
            total_receipts REAL,
            sales_plan REAL,
            achievement_percent REAL,
            calculated_kpi REAL,
            fixed_salary REAL,
            total_salary REAL,
            created_at TEXT,
            FOREIGN KEY(employee_id) REFERENCES employees(id)
        )
    """)

    conn.commit()
    conn.close()


def insert_demo_data():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT COUNT(*) FROM employees")
    count = cursor.fetchone()[0]

    if count == 0:
        cursor.execute("""
            INSERT INTO employees (full_name, department, position, is_active)
            VALUES (?, ?, ?, ?)
        """, ("Cristina Vieru", "Bălți", "Manager vânzări", 1))

        employee_id = cursor.lastrowid

        cursor.execute("""
            INSERT INTO monthly_plan (month, employee_id, budget, fixed_salary, sales_plan, notes)
            VALUES (?, ?, ?, ?, ?, ?)
        """, ("2026-04", employee_id, 10000, 8000, 1000000, "Plan demo aprilie 2026"))

        receipts = [
            ("2026-04-10", employee_id, "Client A", "OP001", 250000, "Approved", "Achitare client"),
            ("2026-04-15", employee_id, "Client B", "OP002", 234978, "Approved", "Achitare client"),
            ("2026-04-20", employee_id, "Client C", "OP003", 50000, "Draft", "Nu intră în calcul")
        ]

        cursor.executemany("""
            INSERT INTO receipts 
            (receipt_date, employee_id, client_name, document_number, amount, status, comment)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, receipts)

    conn.commit()
    conn.close()


# =========================
# FUNCȚII AJUTĂTOARE
# =========================

def get_employees():
    conn = get_connection()
    df = pd.read_sql_query("SELECT * FROM employees WHERE is_active = 1", conn)
    conn.close()
    return df


def calculate_kpi(total_receipts, sales_plan):
    """
    Regulă:
    - până la 1.000.000 MDL se aplică 2%
    - peste 1.000.000 MDL se aplică 2.5%
    - dacă planul nu este îndeplinit, penalizare -0.5% din total încasări
    """

    threshold = 1_000_000

    if total_receipts <= threshold:
        kpi = total_receipts * 0.02
    else:
        kpi = threshold * 0.02 + (total_receipts - threshold) * 0.025

    if sales_plan > 0 and total_receipts < sales_plan:
        penalty = total_receipts * 0.005
        kpi = kpi - penalty

    return round(kpi, 2)


def get_total_approved_receipts(month, employee_id):
    conn = get_connection()

    query = """
        SELECT COALESCE(SUM(amount), 0) as total
        FROM receipts
        WHERE substr(receipt_date, 1, 7) = ?
        AND employee_id = ?
        AND status = 'Approved'
    """

    cursor = conn.cursor()
    cursor.execute(query, (month, employee_id))
    total = cursor.fetchone()[0]

    conn.close()
    return total


def get_monthly_plan(month, employee_id):
    conn = get_connection()

    query = """
        SELECT *
        FROM monthly_plan
        WHERE month = ?
        AND employee_id = ?
        ORDER BY id DESC
        LIMIT 1
    """

    df = pd.read_sql_query(query, conn, params=(month, employee_id))
    conn.close()

    if df.empty:
        return None

    return df.iloc[0]


# =========================
# APLICAȚIA STREAMLIT
# =========================

st.set_page_config(
    page_title="Aplicație KPI",
    layout="wide"
)

create_tables()
insert_demo_data()

st.title("Aplicație Python pentru automatizarea KPI fără Excel")

menu = st.sidebar.radio(
    "Meniu",
    [
        "Angajați",
        "Plan lunar",
        "Încasări",
        "Calcul KPI",
        "Rapoarte",
        "Export"
    ]
)

employees_df = get_employees()


# =========================
# MENIU ANGAJAȚI
# =========================

if menu == "Angajați":
    st.header("Angajați")

    with st.form("add_employee"):
        full_name = st.text_input("Nume complet")
        department = st.text_input("Departament")
        position = st.text_input("Funcție")

        submitted = st.form_submit_button("Adaugă angajat")

        if submitted:
            if full_name:
                conn = get_connection()
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT INTO employees (full_name, department, position, is_active)
                    VALUES (?, ?, ?, ?)
                """, (full_name, department, position, 1))
                conn.commit()
                conn.close()
                st.success("Angajat adăugat cu succes.")
                st.rerun()
            else:
                st.error("Completează numele angajatului.")

    st.subheader("Lista angajaților")
    st.dataframe(get_employees(), use_container_width=True)


# =========================
# MENIU PLAN LUNAR
# =========================

elif menu == "Plan lunar":
    st.header("Plan lunar")

    if employees_df.empty:
        st.warning("Nu există angajați. Adaugă întâi un angajat.")
    else:
        employee_options = dict(zip(employees_df["full_name"], employees_df["id"]))

        with st.form("monthly_plan_form"):
            month = st.text_input("Luna", value="2026-04")
            selected_employee = st.selectbox("Angajat", list(employee_options.keys()))
            budget = st.number_input("Buget KPI", min_value=0.0, value=10000.0)
            fixed_salary = st.number_input("Salariu fix", min_value=0.0, value=8000.0)
            sales_plan = st.number_input("Plan încasări", min_value=0.0, value=1000000.0)
            notes = st.text_area("Comentarii")

            submitted = st.form_submit_button("Salvează planul")

            if submitted:
                employee_id = employee_options[selected_employee]

                conn = get_connection()
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT INTO monthly_plan 
                    (month, employee_id, budget, fixed_salary, sales_plan, notes)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (month, employee_id, budget, fixed_salary, sales_plan, notes))
                conn.commit()
                conn.close()

                st.success("Plan lunar salvat.")

    st.subheader("Planuri existente")
    conn = get_connection()
    plans = pd.read_sql_query("""
        SELECT 
            monthly_plan.id,
            monthly_plan.month,
            employees.full_name,
            monthly_plan.budget,
            monthly_plan.fixed_salary,
            monthly_plan.sales_plan,
            monthly_plan.notes
        FROM monthly_plan
        JOIN employees ON employees.id = monthly_plan.employee_id
        ORDER BY monthly_plan.month DESC
    """, conn)
    conn.close()
    st.dataframe(plans, use_container_width=True)


# =========================
# MENIU ÎNCASĂRI
# =========================

elif menu == "Încasări":
    st.header("Încasări")

    if employees_df.empty:
        st.warning("Nu există angajați. Adaugă întâi un angajat.")
    else:
        employee_options = dict(zip(employees_df["full_name"], employees_df["id"]))

        with st.form("receipt_form"):
            receipt_date = st.date_input("Data încasării", value=date.today())
            selected_employee = st.selectbox("Angajat", list(employee_options.keys()))
            client_name = st.text_input("Client")
            document_number = st.text_input("Număr document")
            amount = st.number_input("Suma", min_value=0.0, value=0.0)
            status = st.selectbox("Status", ["Draft", "Sent", "Approved", "Rejected"])
            comment = st.text_area("Comentariu")

            submitted = st.form_submit_button("Adaugă încasare")

            if submitted:
                employee_id = employee_options[selected_employee]

                conn = get_connection()
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT INTO receipts 
                    (receipt_date, employee_id, client_name, document_number, amount, status, comment)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (
                    str(receipt_date),
                    employee_id,
                    client_name,
                    document_number,
                    amount,
                    status,
                    comment
                ))
                conn.commit()
                conn.close()

                st.success("Încasare adăugată.")

    st.subheader("Lista încasărilor")

    conn = get_connection()
    receipts_df = pd.read_sql_query("""
        SELECT 
            receipts.id,
            receipts.receipt_date,
            employees.full_name,
            receipts.client_name,
            receipts.document_number,
            receipts.amount,
            receipts.status,
            receipts.comment
        FROM receipts
        JOIN employees ON employees.id = receipts.employee_id
        ORDER BY receipts.receipt_date DESC
    """, conn)
    conn.close()

    st.dataframe(receipts_df, use_container_width=True)


# =========================
# MENIU CALCUL KPI
# =========================

elif menu == "Calcul KPI":
    st.header("Calcul KPI")

    if employees_df.empty:
        st.warning("Nu există angajați.")
    else:
        employee_options = dict(zip(employees_df["full_name"], employees_df["id"]))

        month = st.text_input("Luna pentru calcul", value="2026-04")
        selected_employee = st.selectbox("Angajat", list(employee_options.keys()))
        employee_id = employee_options[selected_employee]

        if st.button("Calculează KPI"):
            plan = get_monthly_plan(month, employee_id)

            if plan is None:
                st.error("Nu există plan lunar pentru acest angajat și această lună.")
            else:
                total_receipts = get_total_approved_receipts(month, employee_id)
                sales_plan = float(plan["sales_plan"])
                fixed_salary = float(plan["fixed_salary"])

                if sales_plan > 0:
                    achievement_percent = total_receipts / sales_plan * 100
                else:
                    achievement_percent = 0

                calculated_kpi = calculate_kpi(total_receipts, sales_plan)
                total_salary = fixed_salary + calculated_kpi

                col1, col2, col3, col4 = st.columns(4)

                col1.metric("Total încasări aprobate", f"{total_receipts:,.2f} MDL")
                col2.metric("Plan încasări", f"{sales_plan:,.2f} MDL")
                col3.metric("Realizare plan", f"{achievement_percent:.2f}%")
                col4.metric("KPI calculat", f"{calculated_kpi:,.2f} MDL")

                st.subheader("Rezultat final")
                st.write(f"Salariu fix: **{fixed_salary:,.2f} MDL**")
                st.write(f"KPI calculat: **{calculated_kpi:,.2f} MDL**")
                st.write(f"Salariu total: **{total_salary:,.2f} MDL**")

                conn = get_connection()
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT INTO kpi_results
                    (month, employee_id, total_receipts, sales_plan, achievement_percent,
                     calculated_kpi, fixed_salary, total_salary, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))
                """, (
                    month,
                    employee_id,
                    total_receipts,
                    sales_plan,
                    achievement_percent,
                    calculated_kpi,
                    fixed_salary,
                    total_salary
                ))
                conn.commit()
                conn.close()

                st.success("Rezultatul KPI a fost salvat.")


# =========================
# MENIU RAPOARTE
# =========================

elif menu == "Rapoarte":
    st.header("Rapoarte KPI")

    conn = get_connection()
    results_df = pd.read_sql_query("""
        SELECT 
            kpi_results.id,
            kpi_results.month,
            employees.full_name,
            employees.department,
            kpi_results.total_receipts,
            kpi_results.sales_plan,
            kpi_results.achievement_percent,
            kpi_results.calculated_kpi,
            kpi_results.fixed_salary,
            kpi_results.total_salary,
            kpi_results.created_at
        FROM kpi_results
        JOIN employees ON employees.id = kpi_results.employee_id
        ORDER BY kpi_results.created_at DESC
    """, conn)
    conn.close()

    if results_df.empty:
        st.info("Nu există rezultate calculate.")
    else:
        st.dataframe(results_df, use_container_width=True)

        total_receipts = results_df["total_receipts"].sum()
        total_kpi = results_df["calculated_kpi"].sum()
        total_salary = results_df["total_salary"].sum()

        col1, col2, col3 = st.columns(3)
        col1.metric("Total încasări", f"{total_receipts:,.2f} MDL")
        col2.metric("Total KPI", f"{total_kpi:,.2f} MDL")
        col3.metric("Total salarii", f"{total_salary:,.2f} MDL")


# =========================
# MENIU EXPORT
# =========================

elif menu == "Export":
    st.header("Export date")

    conn = get_connection()

    results_df = pd.read_sql_query("""
        SELECT 
            kpi_results.month,
            employees.full_name,
            employees.department,
            kpi_results.total_receipts,
            kpi_results.sales_plan,
            kpi_results.achievement_percent,
            kpi_results.calculated_kpi,
            kpi_results.fixed_salary,
            kpi_results.total_salary,
            kpi_results.created_at
        FROM kpi_results
        JOIN employees ON employees.id = kpi_results.employee_id
    """, conn)

    receipts_df = pd.read_sql_query("""
        SELECT 
            receipts.receipt_date,
            employees.full_name,
            receipts.client_name,
            receipts.document_number,
            receipts.amount,
            receipts.status,
            receipts.comment
        FROM receipts
        JOIN employees ON employees.id = receipts.employee_id
    """, conn)

    conn.close()

    st.subheader("Export rezultate KPI")

    if not results_df.empty:
        excel_file = "export_kpi_results.xlsx"
        results_df.to_excel(excel_file, index=False)

        with open(excel_file, "rb") as file:
            st.download_button(
                label="Descarcă rezultate KPI în Excel",
                data=file,
                file_name=excel_file,
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            )
    else:
        st.info("Nu există rezultate KPI pentru export.")

    st.subheader("Export încasări")

    if not receipts_df.empty:
        excel_file_receipts = "export_receipts.xlsx"
        receipts_df.to_excel(excel_file_receipts, index=False)

        with open(excel_file_receipts, "rb") as file:
            st.download_button(
                label="Descarcă încasări în Excel",
                data=file,
                file_name=excel_file_receipts,
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            )
    else:
        st.info("Nu există încasări pentru export.")
        #Test super test