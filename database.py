import sqlite3
import hashlib
import pandas as pd
import os

# En Streamlit Cloud el directorio de la app es de solo lectura.
# Usamos /tmp si el directorio de la app no es escribible.
_app_dir = os.path.dirname(os.path.abspath(__file__))
_db_local = os.path.join(_app_dir, "timetracker.db")
if os.access(_app_dir, os.W_OK):
    DB_NAME = _db_local
else:
    DB_NAME = "/tmp/timetracker.db"

def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

def get_connection():
    conn = sqlite3.connect(DB_NAME, check_same_thread=False)
    conn.execute("PRAGMA foreign_keys = ON")   # Activar claves foráneas en SQLite
    return conn

def init_db():
    conn = get_connection()
    c = conn.cursor()

    # Tabla de usuarios
    c.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('admin','manager','employee')),
            name TEXT NOT NULL
        )
    ''')

    # Tabla de proyectos
    c.execute('''
        CREATE TABLE IF NOT EXISTS projects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            description TEXT
        )
    ''')

    # Tabla de asignaciones: qué empleados están asignados a qué proyectos
    c.execute('''
        CREATE TABLE IF NOT EXISTS project_assignments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            project_id INTEGER NOT NULL,
            assigned_by INTEGER NOT NULL,
            UNIQUE(user_id, project_id),
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE,
            FOREIGN KEY(assigned_by) REFERENCES users(id) ON DELETE SET NULL
        )
    ''')

    # Tabla de fichajes activos (clock-in sin clock-out)
    c.execute('''
        CREATE TABLE IF NOT EXISTS active_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER UNIQUE NOT NULL,
            project_id INTEGER NOT NULL,
            start_time TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE
        )
    ''')

    # Tabla de registros de tiempo completados
    c.execute('''
        CREATE TABLE IF NOT EXISTS time_entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            project_id INTEGER,
            hours REAL NOT NULL,
            date TEXT NOT NULL,
            start_time TEXT,
            end_time TEXT,
            assigned_by INTEGER,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE SET NULL,
            FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE SET NULL,
            FOREIGN KEY(assigned_by) REFERENCES users(id) ON DELETE SET NULL
        )
    ''')

    # Admin por defecto
    c.execute("SELECT * FROM users WHERE username='admin'")
    if not c.fetchone():
        c.execute("INSERT INTO users (username, password, role, name) VALUES (?, ?, ?, ?)",
                  ('admin', hash_password('admin123'), 'admin', 'Administrador Principal'))

        # Datos de prueba
        c.execute("INSERT INTO users (username, password, role, name) VALUES (?, ?, ?, ?)",
                  ('laura_m', hash_password('1234'), 'manager', 'Laura Manager'))
        c.execute("INSERT INTO users (username, password, role, name) VALUES (?, ?, ?, ?)",
                  ('carlos_e', hash_password('1234'), 'employee', 'Carlos Empleado'))
        c.execute("INSERT INTO users (username, password, role, name) VALUES (?, ?, ?, ?)",
                  ('ana_e', hash_password('1234'), 'employee', 'Ana Empleado'))

        c.execute("INSERT INTO projects (name, description) VALUES (?, ?)",
                  ('Migración a la Nube', 'Migración de la infraestructura principal a AWS'))
        c.execute("INSERT INTO projects (name, description) VALUES (?, ?)",
                  ('App Móvil', 'Desarrollo de la app móvil para Android/iOS'))
        c.execute("INSERT INTO projects (name, description) VALUES (?, ?)",
                  ('Auditoría de Seguridad', 'Revisión y pentesting anual'))

        # Asignar proyectos a empleados (laura_m=2, carlos_e=3, ana_e=4)
        c.execute("INSERT INTO project_assignments (user_id, project_id, assigned_by) VALUES (?, ?, ?)", (3, 1, 2))
        c.execute("INSERT INTO project_assignments (user_id, project_id, assigned_by) VALUES (?, ?, ?)", (3, 2, 2))
        c.execute("INSERT INTO project_assignments (user_id, project_id, assigned_by) VALUES (?, ?, ?)", (4, 2, 2))
        c.execute("INSERT INTO project_assignments (user_id, project_id, assigned_by) VALUES (?, ?, ?)", (4, 3, 2))

        import datetime
        today = datetime.date.today()
        c.execute("INSERT INTO time_entries (user_id, project_id, hours, date, assigned_by) VALUES (?, ?, ?, ?, ?)",
                  (3, 1, 8.0, str(today - datetime.timedelta(days=2)), 2))
        c.execute("INSERT INTO time_entries (user_id, project_id, hours, date, assigned_by) VALUES (?, ?, ?, ?, ?)",
                  (4, 2, 6.0, str(today - datetime.timedelta(days=1)), 2))

    conn.commit()
    conn.close()


# ─── Usuarios ───────────────────────────────────────────────────────────────

def authenticate(username, password):
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT id, username, role, name FROM users WHERE username=? AND password=?",
              (username, hash_password(password)))
    user = c.fetchone()
    conn.close()
    if user:
        return {"id": user[0], "username": user[1], "role": user[2], "name": user[3]}
    return None

def add_user(username, password, role, name):
    try:
        conn = get_connection()
        c = conn.cursor()
        c.execute("INSERT INTO users (username, password, role, name) VALUES (?, ?, ?, ?)",
                  (username, hash_password(password), role, name))
        conn.commit()
        conn.close()
        return True
    except sqlite3.IntegrityError:
        return False

def get_all_users():
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT id, username, role, name FROM users ORDER BY role, name")
    users = c.fetchall()
    conn.close()
    return [{"id": u[0], "username": u[1], "role": u[2], "name": u[3]} for u in users]

def delete_user(user_id):
    conn = get_connection()
    c = conn.cursor()
    # Primero eliminar sesión activa si la tiene
    c.execute("DELETE FROM active_sessions WHERE user_id=?", (user_id,))
    c.execute("DELETE FROM users WHERE id=?", (user_id,))
    conn.commit()
    conn.close()


# ─── Proyectos ───────────────────────────────────────────────────────────────

def add_project(name, description):
    try:
        conn = get_connection()
        c = conn.cursor()
        c.execute("INSERT INTO projects (name, description) VALUES (?, ?)", (name, description))
        conn.commit()
        conn.close()
        return True
    except sqlite3.IntegrityError:
        return False

def get_projects():
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT id, name, description FROM projects ORDER BY name")
    projects = c.fetchall()
    conn.close()
    return [{"id": p[0], "name": p[1], "description": p[2]} for p in projects]

def delete_project(project_id):
    conn = get_connection()
    c = conn.cursor()
    # Cerrar cualquier sesión activa en este proyecto
    c.execute("DELETE FROM active_sessions WHERE project_id=?", (project_id,))
    c.execute("DELETE FROM projects WHERE id=?", (project_id,))
    conn.commit()
    conn.close()


# ─── Asignaciones Empleado ↔ Proyecto ────────────────────────────────────────

def assign_project_to_user(user_id, project_id, assigned_by):
    """Asigna un proyecto a un empleado. Devuelve True si OK, False si ya existe."""
    try:
        conn = get_connection()
        c = conn.cursor()
        c.execute("INSERT INTO project_assignments (user_id, project_id, assigned_by) VALUES (?, ?, ?)",
                  (user_id, project_id, assigned_by))
        conn.commit()
        conn.close()
        return True
    except sqlite3.IntegrityError:
        return False

def remove_project_assignment(user_id, project_id):
    conn = get_connection()
    c = conn.cursor()
    c.execute("DELETE FROM project_assignments WHERE user_id=? AND project_id=?", (user_id, project_id))
    conn.commit()
    conn.close()

def get_projects_for_user(user_id):
    """Proyectos asignados a un empleado concreto."""
    conn = get_connection()
    c = conn.cursor()
    c.execute('''
        SELECT p.id, p.name, p.description
        FROM projects p
        JOIN project_assignments pa ON p.id = pa.project_id
        WHERE pa.user_id = ?
        ORDER BY p.name
    ''', (user_id,))
    projects = c.fetchall()
    conn.close()
    return [{"id": p[0], "name": p[1], "description": p[2]} for p in projects]

def get_assignments():
    """Todas las asignaciones con datos legibles."""
    conn = get_connection()
    c = conn.cursor()
    c.execute('''
        SELECT u.name, p.name, a.name
        FROM project_assignments pa
        JOIN users u ON pa.user_id = u.id
        JOIN projects p ON pa.project_id = p.id
        JOIN users a ON pa.assigned_by = a.id
        ORDER BY u.name, p.name
    ''')
    rows = c.fetchall()
    conn.close()
    if rows:
        return pd.DataFrame(rows, columns=['Empleado', 'Proyecto', 'Asignado Por'])
    return pd.DataFrame(columns=['Empleado', 'Proyecto', 'Asignado Por'])


# ─── Fichaje (clock-in / clock-out) ─────────────────────────────────────────

def clock_in(user_id, project_id):
    """Inicia un fichaje. Devuelve True si OK, False si ya tiene sesión abierta."""
    import datetime
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        conn = get_connection()
        c = conn.cursor()
        c.execute("INSERT INTO active_sessions (user_id, project_id, start_time) VALUES (?, ?, ?)",
                  (user_id, project_id, now))
        conn.commit()
        conn.close()
        return True
    except sqlite3.IntegrityError:
        return False  # Ya tiene sesión activa

def clock_out(user_id):
    """Cierra el fichaje activo y crea un time_entry. Devuelve horas trabajadas o None."""
    import datetime
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT id, project_id, start_time FROM active_sessions WHERE user_id=?", (user_id,))
    session = c.fetchone()
    if not session:
        conn.close()
        return None

    session_id, project_id, start_time_str = session
    start_dt = datetime.datetime.strptime(start_time_str, "%Y-%m-%d %H:%M:%S")
    end_dt = datetime.datetime.now()
    hours = round((end_dt - start_dt).total_seconds() / 3600, 2)
    date_str = end_dt.strftime("%Y-%m-%d")
    end_str = end_dt.strftime("%Y-%m-%d %H:%M:%S")

    c.execute('''
        INSERT INTO time_entries (user_id, project_id, hours, date, start_time, end_time, assigned_by)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    ''', (user_id, project_id, hours, date_str, start_time_str, end_str, user_id))
    c.execute("DELETE FROM active_sessions WHERE id=?", (session_id,))
    conn.commit()
    conn.close()
    return hours

def get_active_session(user_id):
    """Devuelve la sesión activa de un usuario o None."""
    conn = get_connection()
    c = conn.cursor()
    c.execute('''
        SELECT s.id, p.name, s.start_time
        FROM active_sessions s
        JOIN projects p ON s.project_id = p.id
        WHERE s.user_id = ?
    ''', (user_id,))
    row = c.fetchone()
    conn.close()
    if row:
        return {"session_id": row[0], "project_name": row[1], "start_time": row[2]}
    return None


# ─── Registros de Tiempo ─────────────────────────────────────────────────────

def get_time_entries(user_id=None):
    """Devuelve registros. Si user_id, filtra por empleado."""
    conn = get_connection()
    c = conn.cursor()
    query = '''
        SELECT t.id,
               COALESCE(u.name, 'Usuario eliminado') as user_name,
               COALESCE(p.name, 'Proyecto eliminado') as project_name,
               t.hours, t.date,
               t.start_time, t.end_time,
               COALESCE(a.name, '-') as assigned_by_name
        FROM time_entries t
        LEFT JOIN users u ON t.user_id = u.id
        LEFT JOIN projects p ON t.project_id = p.id
        LEFT JOIN users a ON t.assigned_by = a.id
    '''
    if user_id:
        c.execute(query + " WHERE t.user_id=? ORDER BY t.date DESC, t.id DESC", (user_id,))
    else:
        c.execute(query + " ORDER BY t.date DESC, t.id DESC")
    entries = c.fetchall()
    conn.close()

    cols = ['ID', 'Usuario', 'Proyecto', 'Horas', 'Fecha', 'Inicio', 'Fin', 'Registrado Por']
    if entries:
        return pd.DataFrame(entries, columns=cols)
    return pd.DataFrame(columns=cols)
