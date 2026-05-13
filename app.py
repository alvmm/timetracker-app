import streamlit as st
import pandas as pd
import datetime
from database import (
    init_db, authenticate,
    add_user, get_all_users, delete_user,
    add_project, get_projects, delete_project,
    assign_project_to_user, remove_project_assignment,
    get_projects_for_user, get_assignments,
    clock_in, clock_out, get_active_session,
    get_time_entries,
)

# ─── Configuración inicial ─────────────────────────────────────────────────────
init_db()
st.set_page_config(page_title="TimeTracker", page_icon="⏱️", layout="wide")

if "user" not in st.session_state:
    st.session_state["user"] = None

# ─── Helpers ───────────────────────────────────────────────────────────────────

ROLE_LABELS = {"admin": "🛡️ Admin", "manager": "💼 Manager", "employee": "👤 Empleado"}

def logout():
    st.session_state["user"] = None
    st.rerun()


# ─── LOGIN ─────────────────────────────────────────────────────────────────────

def login():
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        st.markdown("<br><br>", unsafe_allow_html=True)
        st.title("⏱️ TimeTracker")
        st.subheader("Iniciar Sesión")
        with st.form("login_form"):
            username = st.text_input("Usuario")
            password = st.text_input("Contraseña", type="password")
            submit = st.form_submit_button("Entrar", use_container_width=True)
            if submit:
                user = authenticate(username, password)
                if user:
                    st.session_state["user"] = user
                    st.rerun()
                else:
                    st.error("❌ Usuario o contraseña incorrectos.")
        with st.expander("💡 Credenciales de prueba"):
            st.markdown("""
| Rol | Usuario | Contraseña |
|-----|---------|------------|
| Admin | `admin` | `admin123` |
| Manager | `laura_m` | `1234` |
| Empleado | `carlos_e` | `1234` |
| Empleado | `ana_e` | `1234` |
            """)


# ─── ADMIN ─────────────────────────────────────────────────────────────────────

def admin_dashboard():
    st.title("🛡️ Panel de Administrador")
    st.caption("Gestión de usuarios y proyectos. Solo el admin puede crear o eliminar perfiles y proyectos.")
    tabs = st.tabs(["👥 Usuarios", "📁 Proyectos", "📊 Historial Global"])

    # ── Tab Usuarios ──────────────────────────────────────────────────────────
    with tabs[0]:
        col_new, col_list = st.columns([1, 2])

        with col_new:
            st.subheader("Crear Usuario")
            with st.form("new_user"):
                new_username = st.text_input("Username", placeholder="ej. jdoe")
                new_name = st.text_input("Nombre Completo")
                new_password = st.text_input("Contraseña", type="password")
                new_role = st.selectbox(
                    "Rol",
                    ["admin", "manager", "employee"],
                    format_func=lambda x: ROLE_LABELS[x],
                )
                if st.form_submit_button("✅ Registrar Usuario", use_container_width=True):
                    if new_username and new_password and new_name:
                        if add_user(new_username, new_password, new_role, new_name):
                            st.success(f"Usuario **{new_username}** creado con éxito.")
                            st.rerun()
                        else:
                            st.error("⚠️ El nombre de usuario ya existe.")
                    else:
                        st.warning("Por favor rellena todos los campos.")

        with col_list:
            st.subheader("Usuarios Existentes")
            users = get_all_users()
            if users:
                df_users = pd.DataFrame(users)
                df_display = df_users.copy()
                df_display["role"] = df_display["role"].map(ROLE_LABELS)
                df_display.columns = ["ID", "Username", "Rol", "Nombre"]
                st.dataframe(df_display, use_container_width=True, hide_index=True)

                csv_users = df_users.to_csv(index=False).encode("utf-8")
                st.download_button("📥 Exportar Usuarios (CSV)", data=csv_users,
                                   file_name="usuarios.csv", mime="text/csv", key="dl_users")

                with st.expander("🗑️ Eliminar Usuario"):
                    options = {f"{u['name']} (@{u['username']}) — {ROLE_LABELS[u['role']]}": u["id"] for u in users}
                    del_label = st.selectbox("Seleccionar usuario", list(options.keys()), key="del_user_sel")
                    if st.button("Eliminar Usuario", type="primary", key="btn_del_user"):
                        del_id = options[del_label]
                        if del_id == st.session_state["user"]["id"]:
                            st.error("No puedes eliminarte a ti mismo.")
                        else:
                            delete_user(del_id)
                            st.success("Usuario eliminado.")
                            st.rerun()

    # ── Tab Proyectos ─────────────────────────────────────────────────────────
    with tabs[1]:
        col_pnew, col_plist = st.columns([1, 2])

        with col_pnew:
            st.subheader("Nuevo Proyecto")
            with st.form("new_project"):
                p_name = st.text_input("Nombre del Proyecto")
                p_desc = st.text_area("Descripción")
                if st.form_submit_button("✅ Crear Proyecto", use_container_width=True):
                    if p_name:
                        if add_project(p_name, p_desc):
                            st.success(f"Proyecto **{p_name}** creado.")
                            st.rerun()
                        else:
                            st.error("Ya existe un proyecto con ese nombre.")
                    else:
                        st.warning("El nombre es obligatorio.")

        with col_plist:
            st.subheader("Proyectos Existentes")
            projects = get_projects()
            if projects:
                df_proj = pd.DataFrame(projects)
                st.dataframe(df_proj, use_container_width=True, hide_index=True)

                csv_proj = df_proj.to_csv(index=False).encode("utf-8")
                st.download_button("📥 Exportar Proyectos (CSV)", data=csv_proj,
                                   file_name="proyectos.csv", mime="text/csv", key="dl_projects")

                with st.expander("🗑️ Eliminar Proyecto"):
                    proj_opts = {p["name"]: p["id"] for p in projects}
                    del_proj_name = st.selectbox("Proyecto a eliminar", list(proj_opts.keys()), key="del_proj_sel")
                    st.warning("⚠️ Eliminar un proyecto borrará también sus asignaciones y sesiones activas.")
                    if st.button("Eliminar Proyecto", type="primary", key="btn_del_proj"):
                        delete_project(proj_opts[del_proj_name])
                        st.success("Proyecto eliminado.")
                        st.rerun()
            else:
                st.info("No hay proyectos aún.")

    # ── Tab Historial Global ───────────────────────────────────────────────────
    with tabs[2]:
        st.subheader("Historial Global de Registros")
        df_entries = get_time_entries()
        if not df_entries.empty:
            col1, col2 = st.columns(2)
            with col1:
                st.markdown("**Horas por Proyecto**")
                st.bar_chart(df_entries.groupby("Proyecto")["Horas"].sum())
            with col2:
                st.markdown("**Horas por Empleado**")
                st.bar_chart(df_entries.groupby("Usuario")["Horas"].sum())
            st.dataframe(df_entries, use_container_width=True, hide_index=True)
            csv = df_entries.to_csv(index=False).encode("utf-8")
            st.download_button("📥 Descargar Historial (CSV)", data=csv,
                               file_name="historial_completo.csv", mime="text/csv")
        else:
            st.info("Aún no hay registros de tiempo.")


# ─── MANAGER ───────────────────────────────────────────────────────────────────

def manager_dashboard():
    st.title("💼 Panel de Manager")
    st.caption("Asigna proyectos a empleados y revisa sus registros. No puedes crear proyectos ni usuarios.")
    tabs = st.tabs(["🔗 Asignar Proyectos", "📊 Reportes"])

    # ── Tab Asignar ───────────────────────────────────────────────────────────
    with tabs[0]:
        employees = [u for u in get_all_users() if u["role"] == "employee"]
        projects = get_projects()

        if not employees:
            st.warning("No hay empleados registrados. Pide al administrador que cree cuentas de empleado.")
        elif not projects:
            st.warning("No hay proyectos creados. Pide al administrador que cree proyectos.")
        else:
            col_assign, col_remove = st.columns(2)

            with col_assign:
                st.subheader("➕ Añadir Asignación")
                with st.form("assign_project"):
                    emp_opts = {f"{u['name']} (@{u['username']})": u["id"] for u in employees}
                    selected_emp = st.selectbox("Empleado", list(emp_opts.keys()))
                    proj_opts = {p["name"]: p["id"] for p in projects}
                    selected_proj = st.selectbox("Proyecto", list(proj_opts.keys()))
                    if st.form_submit_button("Asignar", use_container_width=True):
                        ok = assign_project_to_user(
                            emp_opts[selected_emp],
                            proj_opts[selected_proj],
                            st.session_state["user"]["id"],
                        )
                        if ok:
                            st.success("✅ Asignación creada.")
                            st.rerun()
                        else:
                            st.warning("Este empleado ya tiene ese proyecto asignado.")

            with col_remove:
                st.subheader("➖ Quitar Asignación")
                df_assign = get_assignments()
                if df_assign.empty:
                    st.info("No hay asignaciones activas.")
                else:
                    st.dataframe(df_assign, use_container_width=True, hide_index=True)
                    # Mostrar opciones de quitar por empleado
                    with st.form("remove_assignment"):
                        emp_opts2 = {f"{u['name']} (@{u['username']})": u["id"] for u in employees}
                        sel_emp2 = st.selectbox("Empleado", list(emp_opts2.keys()), key="rm_emp")
                        emp_id2 = emp_opts2[sel_emp2]
                        assigned_projs = get_projects_for_user(emp_id2)
                        if assigned_projs:
                            proj_opts2 = {p["name"]: p["id"] for p in assigned_projs}
                            sel_proj2 = st.selectbox("Proyecto a desasignar", list(proj_opts2.keys()), key="rm_proj")
                            if st.form_submit_button("Quitar Asignación", use_container_width=True):
                                remove_project_assignment(emp_id2, proj_opts2[sel_proj2])
                                st.success("Asignación eliminada.")
                                st.rerun()
                        else:
                            st.info("Este empleado no tiene proyectos asignados.")
                            st.form_submit_button("Quitar Asignación", disabled=True, use_container_width=True)

    # ── Tab Reportes ──────────────────────────────────────────────────────────
    with tabs[1]:
        st.subheader("Registros del Equipo")
        df_entries = get_time_entries()
        if not df_entries.empty:
            proj_filter = st.selectbox("Filtrar por Proyecto",
                                        ["Todos"] + sorted(df_entries["Proyecto"].unique().tolist()))
            df_show = df_entries if proj_filter == "Todos" else df_entries[df_entries["Proyecto"] == proj_filter]

            c1, c2 = st.columns(2)
            c1.metric("Total Horas en vista", f"{df_show['Horas'].sum():.2f} hrs")
            c2.metric("Registros", len(df_show))
            st.bar_chart(df_show.groupby("Usuario")["Horas"].sum())
            st.dataframe(df_show, use_container_width=True, hide_index=True)
            csv = df_show.to_csv(index=False).encode("utf-8")
            st.download_button("📥 Descargar Reporte (CSV)", data=csv,
                               file_name="reporte_manager.csv", mime="text/csv")
        else:
            st.info("Aún no hay registros de tiempo.")


# ─── EMPLEADO ──────────────────────────────────────────────────────────────────

def employee_dashboard():
    user = st.session_state["user"]
    st.title(f"👤 Hola, {user['name']}")
    st.caption("Ficha o desfich tu jornada. Solo puedes trabajar en proyectos que te han asignado.")

    # Proyectos asignados a este empleado
    assigned_projects = get_projects_for_user(user["id"])
    # Sesión activa
    active = get_active_session(user["id"])

    tabs = st.tabs(["⏱️ Fichaje", "📊 Mis Registros"])

    # ── Tab Fichaje ───────────────────────────────────────────────────────────
    with tabs[0]:
        if not assigned_projects:
            st.warning("⚠️ No tienes proyectos asignados. Contacta con tu manager.")
        else:
            # Estado actual
            if active:
                st.success(f"🟢 **Fichado** en proyecto: **{active['project_name']}**")
                st.caption(f"Inicio: {active['start_time']}")

                # Mostrar tiempo transcurrido
                try:
                    start_dt = datetime.datetime.strptime(active["start_time"], "%Y-%m-%d %H:%M:%S")
                    elapsed = datetime.datetime.now() - start_dt
                    total_secs = int(elapsed.total_seconds())
                    h, rem = divmod(total_secs, 3600)
                    m, s = divmod(rem, 60)
                    st.info(f"⏳ Tiempo transcurrido: **{h:02d}:{m:02d}:{s:02d}**")
                except Exception:
                    pass

                st.markdown("---")
                if st.button("🔴 DESFICHAR", use_container_width=True, type="primary"):
                    hours = clock_out(user["id"])
                    if hours is not None:
                        st.success(f"✅ Jornada cerrada. Has trabajado **{hours:.2f} horas**.")
                        st.balloons()
                        st.rerun()
                    else:
                        st.error("No se encontró sesión activa.")
            else:
                st.info("🔴 No estás fichado actualmente.")
                st.markdown("---")
                st.subheader("Selecciona proyecto y ficha")

                proj_opts = {p["name"]: p["id"] for p in assigned_projects}
                selected_proj = st.selectbox("📁 Proyecto", list(proj_opts.keys()))

                if st.button("🟢 FICHAR", use_container_width=True, type="primary"):
                    ok = clock_in(user["id"], proj_opts[selected_proj])
                    if ok:
                        st.success(f"✅ Fichado en **{selected_proj}**. ¡Buena jornada!")
                        st.rerun()
                    else:
                        st.error("Ya tienes una sesión activa. Desfíchate primero.")

    # ── Tab Mis Registros ─────────────────────────────────────────────────────
    with tabs[1]:
        st.subheader("Mi Historial de Trabajo")
        # Filtrar por user_id directamente en DB (seguro)
        df_mine = get_time_entries(user_id=user["id"])

        if not df_mine.empty:
            c1, c2 = st.columns(2)
            c1.metric("Total horas trabajadas", f"{df_mine['Horas'].sum():.2f} hrs")
            c2.metric("Número de registros", len(df_mine))

            # Gráfico por fecha
            st.bar_chart(df_mine.groupby("Fecha")["Horas"].sum())
            st.dataframe(df_mine, use_container_width=True, hide_index=True)

            csv = df_mine.to_csv(index=False).encode("utf-8")
            st.download_button("📥 Descargar mis registros (CSV)", data=csv,
                               file_name="mis_registros.csv", mime="text/csv")
        else:
            st.info("Aún no tienes horas registradas.")


# ─── MAIN ──────────────────────────────────────────────────────────────────────

def main():
    if st.session_state["user"] is None:
        login()
        return

    with st.sidebar:
        st.title("⏱️ TimeTracker")
        user = st.session_state["user"]
        st.markdown(f"**{user['name']}**")
        st.caption(ROLE_LABELS.get(user["role"], user["role"]))
        st.divider()

        # Mostrar estado de fichaje en sidebar si es empleado
        if user["role"] == "employee":
            active = get_active_session(user["id"])
            if active:
                st.success(f"🟢 Fichado: {active['project_name']}")
            else:
                st.error("🔴 Sin fichar")
            st.divider()

        if st.button("🚪 Cerrar Sesión", use_container_width=True):
            logout()

    role = st.session_state["user"]["role"]
    if role == "admin":
        admin_dashboard()
    elif role == "manager":
        manager_dashboard()
    elif role == "employee":
        employee_dashboard()
    else:
        st.error("Rol desconocido. Contacta con el administrador.")


if __name__ == "__main__":
    main()
