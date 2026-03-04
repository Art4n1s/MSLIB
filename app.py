from flask import Flask, render_template, redirect, url_for, flash, session, request, abort
from models.mslib import LibreriaSistema, Valoracion, Comentario, Libro, Prestamo
import threading
import time
from datetime import datetime,timedelta
import sys
import os
import uuid
app = Flask(__name__)
app.secret_key = "clave_secreta"
sistema = LibreriaSistema()

# Comentarios en memoria: { isbn: [ { "usuario": "nombre", "texto": "..." , "fecha": "..." }, ... ] }
comentarios_por_isbn = {}

def cargar_usuario_por_sesion():
    codigo = session.get("codigo_usuario")
    if codigo:
        usuario = next((u for u in sistema.usuarios if u.codigo == codigo), None)
        sistema.usuarioActual = usuario
        return usuario
    return None

def iniciar_notificador():
    def loop():
        while True:
            try:
                sistema.notificarFechasDeVencimientos()
            except Exception as e:
                print("Error en notificador:", e)
            time.sleep(5)  # cada 5 segundos

    hilo = threading.Thread(target=loop, daemon=True)
    hilo.start()

# ----------------- Home (catalogo agrupado por ISBN) -----------------
@app.route('/')
def home():
    usuario = cargar_usuario_por_sesion()

    # SI ES BIBLIOTECARIO → IR AL PANEL ADMIN
    if usuario and getattr(usuario, "rol", "") == "bibliotecario":
        return redirect(url_for("admin_panel"))
    
    if not usuario:
        flash("Debes iniciar sesión para ver el catálogo.")
        return redirect(url_for("login_form"))

    query = request.args.get("q", "").strip().lower()

    agrupados = {}

    for libro in sistema.libros:

        # Filtro buscador
        if query:
            if query not in libro.titulo.lower() and \
               query not in libro.autor.lower() and \
               query not in libro.isbn.lower():
                continue

        if libro.isbn not in agrupados:
            agrupados[libro.isbn] = {
                "isbn": libro.isbn,
                "titulo": libro.titulo,
                "autor": libro.autor,
                "categoria": libro.categoria,
                "portada": libro.portada,
                "disponibles": 0
            }

        if libro.disponibilidad:
            agrupados[libro.isbn]["disponibles"] += 1

    catalogo = list(agrupados.values())

    # RECOMENDACIONES
    recomendaciones = []

    if usuario and hasattr(usuario, "cursos"):
        cursos_usuario = usuario.cursos

        for curso in cursos_usuario:
            for item in catalogo:
                if item["categoria"] == curso:
                    recomendaciones.append(item)
                    break

    return render_template(
        "index.html",
        catalogo=catalogo,
        recomendaciones=recomendaciones,
        usuario=usuario,
        query=query
    )

# ----------------- Login / Logout -----------------

@app.route("/registro", methods=["GET", "POST"])
def registro():
    if request.method == "POST":
        codigo = request.form["codigo"]
        nombre = request.form["nombre"]
        email = request.form["email"]
        password = request.form["password"]

        exito = sistema.registrarUsuario(codigo, nombre, email, password)

        if not exito:
            flash("El código o email ya están registrados")
            return redirect(url_for("registro"))

        flash("Usuario registrado correctamente")
        return redirect(url_for("login_form"))

    return render_template("registro.html")

@app.route('/login', methods=['GET', 'POST'])
def login_form():
    if request.method == "POST":
        codigo = request.form.get("codigo")
        password = request.form.get("password")

        if sistema.login(codigo, password):
            session["codigo_usuario"] = codigo
            return redirect(url_for("home"))
        else:
            flash("Credenciales incorrectas")

    return render_template("login.html", usuario=None)

@app.route('/logout')
def logout():
    session.clear()
    sistema.logout()
    return redirect(url_for("home"))

# Mostrar perfil (ya deberías tener algo similar; esto asegura que se pase lo necesario)
@app.route('/perfil')
def perfil():
    usuario = cargar_usuario_por_sesion()
    if not usuario:
        flash("Inicia sesión para ver tu perfil.")
        return redirect(url_for('login_form'))

    # No mostramos contraseña ni favoritos aquí por diseño
    # Pasamos los cursos como lista para la plantilla
    return render_template('perfil.html', usuario=usuario)


# Editar datos (nombre, correo, cursos)
@app.route('/perfil/editar', methods=['GET', 'POST'])
def perfil_editar():
    usuario = cargar_usuario_por_sesion()
    if not usuario:
        flash("Inicia sesión para editar tu perfil.")
        return redirect(url_for('login_form'))

    # cargar lista completa de cursos desde el sistema (repositorio)
    # asumimos que en LibreriaSistema hiciste: self.cursos = self.repositorioDeCursos.cargarTodos()
    todos_los_cursos = getattr(sistema, "cursos", [])  # lista de objetos Curso

    if request.method == 'POST':
        # nombre/correo opcionales
        nuevo_nombre = (request.form.get('nombre') or '').strip() or usuario.nombre
        nuevo_correo = (request.form.get('correo') or '').strip() or usuario.email

        # recibimos cursos seleccionados por JS en hidden input 'selected_courses'
        selected = (request.form.get('selected_courses') or '').strip()
        # formato esperado: "BMA09,CBS02,..." -> convertir a lista sin espacios
        nuevos_cursos = [c.strip() for c in selected.split(',') if c.strip()]

        # llamar al método renombrado que persiste la info
        success = sistema.actualizarInformacionDeUsuario(usuario.codigo, nuevo_nombre,nuevo_correo,None, nuevos_cursos)

        if not success:
            flash("No se pudo actualizar la información. Intenta de nuevo.")
            return redirect(url_for('perfil_editar'))

        # actualizar usuario en sesión/objeto en memoria
        usuario.modificarNombre(nuevo_nombre)
        usuario.modificarCorreo(nuevo_correo)
        usuario.cursos = nuevos_cursos

        flash("Datos actualizados correctamente.")
        return redirect(url_for('perfil'))

    # GET: preparar datos para el template
    # convertir cursos a diccionarios simples para Jinja (codigo,nombre,ciclo)
    # agrupar cursos por ciclo
    cursos_por_ciclo = {i: [] for i in range(1, 13)}

    for c in todos_los_cursos:
        if 1 <= int(c.ciclo) <= 12:
            cursos_por_ciclo[int(c.ciclo)].append({
                "codigo": c.codigo,
                "nombre": c.nombre,
                "ciclo": c.ciclo
            })

    cursos_usuario = set(getattr(usuario, "cursos", []) or [])

    return render_template(
        'perfil_editar.html',
        usuario=usuario,
        cursos_por_ciclo=cursos_por_ciclo,
        cursos_usuario=cursos_usuario
    )

# Cambiar contraseña
@app.route('/perfil/cambiar_password', methods=['GET', 'POST'])
def perfil_cambiar_password():
    usuario = cargar_usuario_por_sesion()
    if not usuario:
        flash("Inicia sesión para cambiar la contraseña.")
        return redirect(url_for('login_form'))

    if request.method == 'POST':
        actual = (request.form.get('actual') or '').strip()
        nueva = (request.form.get('nueva') or '').strip()
        confirmar = (request.form.get('confirmar') or '').strip()

        if not usuario.verificarPassword(actual):
            flash("La contraseña actual es incorrecta.")
            return redirect(url_for('perfil_cambiar_password'))

        if not nueva:
            flash("Escribe una nueva contraseña válida.")
            return redirect(url_for('perfil_cambiar_password'))

        if nueva != confirmar:
            flash("La nueva contraseña y su confirmación no coinciden.")
            return redirect(url_for('perfil_cambiar_password'))

        # cambiar contraseña en la entidad y persistir
        usuario.modificarPassword(nueva)
        # persistir en CSV (si tu repositorio y método se llaman distinto ajústalo)
        try:
            sistema.repositorioDeUsuarios.guardarTodos(sistema.usuarios)
        except Exception:
            # si usas sistema.actualizar_usuario que persiste, úsala en su lugar:
            # sistema.actualizar_usuario(usuario.codigo, usuario.nombre, getattr(usuario,'cursos',[]), usuario.email, nueva)
            pass

        flash("Contraseña modificada correctamente.")
        return redirect(url_for('perfil'))

    return render_template('perfil_editar_password.html', usuario=usuario)

# ----------------- Reservar por ID directo -----------------
@app.route('/reservar/<id_libro>')
def reservar_web(id_libro):
    usuario = cargar_usuario_por_sesion()
    if not usuario:
        flash("Debes iniciar sesión para reservar.")
        return redirect(url_for("login_form"))

    success = sistema.reservarLibro(id_libro, usuario.codigo)

    flash("Reserva creada." if success else "No se pudo reservar el libro.")
    return redirect(request.referrer or url_for("home"))

# ----------------- Reservar por ISBN (elige primera copia disponible) -----------------
@app.route('/reservar_isbn/<isbn>')
def reservar_por_isbn(isbn):
    usuario = cargar_usuario_por_sesion()
    if not usuario:
        flash("Debes iniciar sesión para reservar.")
        return redirect(url_for("login_form"))

    copia = next(
        (l for l in sistema.libros
         if l.isbn == isbn and getattr(l, "disponibilidad", False)),
        None
    )

    if not copia:
        flash("No hay copias disponibles para ese ISBN.")
        return redirect(request.referrer or url_for("home"))

    success = sistema.reservarLibro(copia.id, usuario.codigo)

    flash("Reserva creada." if success else "No se pudo reservar el libro.")
    return redirect(request.referrer or url_for("home"))

# ----------------- Cancelar reserva (por id de copia) -----------------
@app.route('/cancelar/<id_reserva>', methods=['GET', 'POST'])
def cancelar_reserva_web(id_reserva):
    usuario = cargar_usuario_por_sesion()
    if not usuario:
        flash("Debes iniciar sesión para cancelar.")
        return redirect(url_for("login_form"))

    # asegurarse que solo el dueño puede cancelar (tu método ya lo valida si lo mejoraste)
    success = sistema.cancelarReservaPorId(id_reserva)
    flash("Reserva cancelada." if success else "No se pudo cancelar la reserva.")
    return redirect(request.referrer or url_for("mis_reservas"))

# ----------------- Vista detalle libro por ISBN -----------------
@app.route("/libro/<isbn>", methods=["GET", "POST"])
def ver_libro(isbn):

    usuario = cargar_usuario_por_sesion()
    isbn = str(isbn).strip()

    # ========================
    # OBTENER COPIAS
    # ========================
    copias = [l for l in sistema.libros if str(l.isbn).strip() == isbn]

    if not copias:
        flash("Libro no encontrado.")
        return redirect(url_for("home"))

    libro_base = copias[0]

    # ========================
    # AGREGAR COMENTARIO
    # ========================
    if request.method == "POST":

        if not usuario:
            flash("Debes iniciar sesión para comentar.")
            return redirect(url_for("ver_libro", isbn=isbn))

        texto = request.form.get("comentario", "").strip()

        if not texto:
            flash("El comentario no puede estar vacío.")
            return redirect(url_for("ver_libro", isbn=isbn))
        
        sistema.agregarComentario(isbn, usuario, texto)

        flash("Comentario agregado.")
        return redirect(url_for("ver_libro", isbn=isbn))

    # ========================
    # DISPONIBLES
    # ========================
    disponibles = sum(1 for c in copias if c.disponibilidad)

    # ========================
    # COMENTARIOS
    # ========================
    comentarios_obj = sistema.obtenerComentariosPorIsbn(isbn)
    # Convertir a dict para la plantilla, si es necesario, o pasar objetos directamente
    comentarios = [c.__dict__ for c in comentarios_obj]

    # ========================
    # VALORACIONES
    # ========================
    valoraciones = sistema.repositorioDeValoraciones.obtenerPorIsbn(isbn)
    valoracion_promedio = sistema.repositorioDeValoraciones.promedioPorIsbn(isbn)

    libro_base.valoracionPromedio = valoracion_promedio

    usuario_valoracion = None
    if usuario:
        for v in valoraciones:
            if str(v.codigoUsuario) == str(usuario.codigo):
                usuario_valoracion = int(v.puntuacion)
                break

    return render_template(
        "libro.html",
        usuario=usuario,
        libro=libro_base,
        disponibles=disponibles,
        comentarios=comentarios,
        usuario_valoracion=usuario_valoracion
    )
# ----------------- Votacion -----------------
@app.route('/libro/<isbn>/valorar', methods=['POST'])
def valorar_libro(isbn):
    usuario = cargar_usuario_por_sesion()
    if not usuario:
        flash("Debes iniciar sesión para valorar.")
        return redirect(url_for('ver_libro', isbn=isbn))

    # leer y validar puntuación
    try:
        puntuacion = int(request.form.get('puntuacion', 0))
        if puntuacion < 1 or puntuacion > 5:
            raise ValueError()
    except Exception:
        flash("Valor inválido. Selecciona 1 a 5 estrellas.")
        return redirect(url_for('ver_libro', isbn=isbn))

    # asegurarnos de que exista el repositorio
    repo = getattr(sistema, "repositorioDeValoraciones", None)
    if repo is None:
        flash("Error: repositorio de valoraciones no configurado.")
        return redirect(url_for('ver_libro', isbn=isbn))

    # cargar todas las valoraciones
    todas = repo.cargarTodos()

    # buscar si ya existe valoración de este usuario para este ISBN
    existente = next((v for v in todas if str(v.isbn) == str(isbn) and str(v.codigoUsuario) == str(usuario.codigo)), None)

    if existente:
        # actualizar puntuación y fecha
        existente.puntuacion = int(puntuacion)
        existente.fecha = datetime.now()
    else:
        # crear nueva valoración con id único
        try:
            next_id = str(max([int(v.id) for v in todas if str(v.id).isdigit()] + [0]) + 1)
        except Exception:
            next_id = str(uuid.uuid4())
        nueva = Valoracion(next_id, isbn, usuario.codigo, int(puntuacion), datetime.now().isoformat())
        todas.append(nueva)

    # persistir cambios
    try:
        repo.guardarTodos(todas)
        # actualizar caché si usas sistema.valoraciones en memoria
        try:
            sistema.valoraciones = repo.cargarTodos()
        except Exception:
            pass

        flash("Gracias — tu valoración fue guardada.")
    except Exception as e:
        print("ERROR guardar valoracion:", e)
        flash("No se pudo guardar la valoración. Intenta de nuevo.")

    return redirect(url_for('ver_libro', isbn=isbn))

@app.route('/comentario/<id_comentario>/votar')
def votar_comentario(id_comentario):
    usuario = cargar_usuario_por_sesion()
    if not usuario:
        flash("Debes iniciar sesión para votar.")
        return redirect(url_for("login_form"))

    tipo = request.args.get("tipo")  # "up" o "down"
    if tipo not in ("up", "down"):
        flash("Tipo de voto inválido.")
        return redirect(request.referrer or url_for("home"))

    success = sistema.votarComentario(id_comentario, usuario.codigo, tipo)
    if not success:
        flash("No se pudo registrar el voto (quizá votaste tu propio comentario).")
    return redirect(request.referrer or url_for("home"))

@app.route("/comentario/<id_comentario>/borrar", methods=["POST"])
def borrar_comentario(id_comentario):

    usuario = cargar_usuario_por_sesion()

    if not usuario:
        flash("Debes iniciar sesión.")
        return redirect(request.referrer)

    comentarios = sistema.repositorioDeComentarios.cargarTodos()

    comentario = next((c for c in comentarios if str(c.id) == str(id_comentario)), None)

    if not comentario:
        flash("Comentario no encontrado.")
        return redirect(request.referrer)

    # Permitir solo si es admin o dueño
    if usuario.rol != "bibliotecario" and str(comentario.codigoUsuario) != str(usuario.codigo):
        flash("No tienes permiso para borrar este comentario.")
        return redirect(request.referrer)

    comentarios = [c for c in comentarios if str(c.id) != str(id_comentario)]

    sistema.repositorioDeComentarios.guardarTodos(comentarios)

    flash("Comentario eliminado.")
    return redirect(request.referrer)

# ----------------- Mis reservas (lista de reservas del usuario) -----------------
@app.route('/mis_reservas')
def mis_reservas():
    usuario = cargar_usuario_por_sesion()
    if not usuario:
        flash("Debes iniciar sesión.")
        return redirect(url_for("login_form"))

    reservas = [ r for r in sistema.reservas if r.codigoUsuario == usuario.codigo ]
    # aquí pasamos también el libro (titulo) para mostrarlo
    reservas_info = []
    for r in reservas:
        libro = sistema.buscarLibroPorId(r.idLibro)
        reservas_info.append({
            "id": r.id,   
            "idLibro": r.idLibro,
            "isbn": libro.isbn if libro else "",
            "titulo": libro.titulo if libro else r.idLibro,
            "fechaReserva": getattr(r, "fechaReserva", "")
        })

    return render_template("mis_reservas.html", usuario=usuario, reservas=reservas_info)

# ----------------- Mis prestamos (solo ver préstamos del usuario) -----------------
@app.route('/mis_prestamos')
def mis_prestamos():
    usuario = cargar_usuario_por_sesion()
    if not usuario:
        flash("Debes iniciar sesión.")
        return redirect(url_for("login_form"))

    prestamos_user = [p for p in sistema.vistaPrestamos if str(p.codigoUsuario) == str(usuario.codigo) and getattr(p, "estado", "activo") == "activo"]

    prestamos_info = []
    for p in prestamos_user:
        libro = sistema.buscarLibroPorId(p.idLibro)
        prestamos_info.append({
            "id": p.id,
            "titulo": libro.titulo if libro else "—",
            "fechaFin": getattr(p, "fechaFin", None)
            # otros campos que uses
        })

    return render_template("mis_prestamos.html", usuario=usuario, prestamos=prestamos_info)

# ----------------- Buzon (igual que antes) -----------------
@app.route('/buzon')
def ver_buzon():
    usuario = cargar_usuario_por_sesion()
    mensajes = []
    if usuario:
        if hasattr(sistema, "repositorioDeBuzones"):
            try:
                todas_notif = sistema.repositorioDeBuzones.cargarTodos()
            except Exception:
                todas_notif = getattr(sistema, "buzones", [])
        else:
            todas_notif = getattr(sistema, "buzones", [])

        mensajes = [n for n in todas_notif if str(n.codigoDestinatario) == str(usuario.codigo)]

    return render_template("buzon.html", usuario=usuario, mensajes=mensajes)

# ---------- ADMIN - Panel principal ----------
@app.route('/admin')
def admin_panel():
    usuario = cargar_usuario_por_sesion()

    if not usuario or getattr(usuario, "rol", "") != "bibliotecario":
        flash("Acceso restringido.")
        return redirect(url_for("home"))

    query = request.args.get("q", "").strip().lower()

    agrupados = {}

    for libro in sistema.libros:

        # Filtro buscador
        if query:
            if query not in libro.titulo.lower() and \
               query not in libro.autor.lower() and \
               query not in libro.isbn.lower():
                continue

        if libro.isbn not in agrupados:
            agrupados[libro.isbn] = {
                "isbn": libro.isbn,
                "titulo": libro.titulo,
                "autor": libro.autor,
                "categoria": libro.categoria,
                "portada": libro.portada,
                "disponibles": 0
            }

        if libro.disponibilidad:
            agrupados[libro.isbn]["disponibles"] += 1

    catalogo = list(agrupados.values())

    return render_template(
        "admin_home.html",
        usuario=usuario,
        catalogo=catalogo,
        query=query
    )


# ---------- ADMIN - Ver reservas activas ----------
@app.route('/admin/reservas')
def admin_reservas_activas():
    usuario = cargar_usuario_por_sesion()
    if not usuario or getattr(usuario, "rol", "") != "bibliotecario":
        flash("Acceso restringido.")
        return redirect(url_for("home"))

    q = request.args.get("q", "").strip().lower()

    reservas_act = [r for r in sistema.reservas if getattr(r, "estado", "activa") == "activa"]
    reservas_info = []
    for r in reservas_act:
        libro = sistema.buscarLibroPorId(r.idLibro)
        user = next((u for u in sistema.usuarios if u.codigo == r.codigoUsuario), None)

        # filtro por codigo o nombre del usuario
        if q:
            user_text = (getattr(user, "nombre", "") or "").lower()
            user_code = str(getattr(user, "codigo", "") or "").lower()
            if q not in user_text and q not in user_code:
                continue

        reservas_info.append({
            "id": r.id,
            "idLibro": r.idLibro,
            "titulo": libro.titulo if libro else "—",
            "isbn": libro.isbn if libro else "—",
            "usuarioNombre": user.nombre if user else "—",
            "usuarioEmail": user.email if user else "—",
            "codigoUsuario": r.codigoUsuario,
            "fechaReserva": getattr(r, "fechaReserva", None),
            "fechaVencimiento": getattr(r, "fechaVencimiento", None)
        })

    return render_template("admin_reservas.html", usuario=usuario, reservas=reservas_info, q=q)


# ---------- ADMIN - Ver préstamos activos ----------
@app.route('/admin/prestamos', methods=['GET', 'POST'])
def admin_prestamos_activas():
    usuario = cargar_usuario_por_sesion()
    if not usuario or getattr(usuario, "rol", "") != "bibliotecario":
        flash("Acceso restringido.")
        return redirect(url_for("home"))

    # POST -> marcar devuelto
    if request.method == "POST":
        prestamo_id = request.form.get("prestamo_id")
        if not prestamo_id:
            flash("ID de préstamo inválido.")
            return redirect(url_for("admin_prestamos_activas"))

        # intentar método del sistema
        if hasattr(sistema, "cancelarPrestamoPorId"):
            success = sistema.cancelarPrestamoPorId(prestamo_id)
        else:
            # fallback: buscar y eliminar/marcar
            prestamo = next((p for p in sistema.vistaPrestamos if str(p.id) == str(prestamo_id)), None)
            if not prestamo:
                success = False
            else:
                libro = next((l for l in sistema.libros if str(l.id) == str(prestamo.idLibro)), None)
                if libro:
                    libro.disponibilidad = True
                # marcar devuelto o eliminar
                try:
                    sistema.vistaPrestamos.remove(prestamo)
                except ValueError:
                    pass
                try:
                    if hasattr(sistema, "repositorioDePrestamos"):
                        sistema.repositorioDePrestamos.guardarTodos(sistema.vistaPrestamos)
                except Exception:
                    pass
                try:
                    if hasattr(sistema, "repositorioDeLibros"):
                        sistema.repositorioDeLibros.guardarTodos(sistema.libros)
                except Exception:
                    pass
                success = True

        flash("Préstamo marcado como devuelto." if success else "No se pudo marcar el préstamo.")
        return redirect(url_for("admin_prestamos_activas"))

    # GET -> listar con filtro
    q = request.args.get("q", "").strip().lower()

    prestamos_act = [p for p in sistema.vistaPrestamos if getattr(p, "estado", "activo") == "activo"]
    prestamos_info = []
    for p in prestamos_act:
        user = next((u for u in sistema.usuarios if str(u.codigo) == str(p.codigoUsuario)), None)
        libro = sistema.buscarLibroPorId(p.idLibro)
        # si hay query, filtrar por codigo o nombre del usuario
        if q:
            user_text = (getattr(user, "nombre", "") or "").lower()
            user_code = str(getattr(user, "codigo", "") or "").lower()
            if q not in user_text and q not in user_code:
                continue

        prestamos_info.append({
            "id": p.id,
            "idLibro": p.idLibro,
            "titulo": libro.titulo if libro else "—",
            "isbn": libro.isbn if libro else "—",
            "usuarioNombre": user.nombre if user else "—",
            "usuarioEmail": user.email if user else "—",
            "codigoUsuario": p.codigoUsuario,
            "fechaInicio": getattr(p, "fechaInicio", None),
            "fechaFin": getattr(p, "fechaFin", None)
        })

    return render_template("admin_prestamos.html", usuario=usuario, prestamos=prestamos_info, q=q)


# ---------- ADMIN - Catálogo (listar + acciones) ----------
@app.route('/admin/catalogo')
def admin_catalogo():
    usuario = cargar_usuario_por_sesion()
    if not usuario or getattr(usuario, "rol", "") != "bibliotecario":
        flash("Acceso restringido.")
        return redirect(url_for("home"))

    # pasar los libros (objetos o dicts)
    libros = sistema.libros  # lista de objetos Libro
    return render_template("admin_catalogo.html", usuario=usuario, libros=libros)


# ---------- ADMIN - Crear libro ----------
@app.route('/admin/catalogo/nuevo', methods=['GET', 'POST'])
def admin_catalogo_nuevo():
    usuario = cargar_usuario_por_sesion()
    if not usuario or getattr(usuario, "rol", "") != "bibliotecario":
        flash("Acceso restringido: solo personal bibliotecario.")
        return redirect(url_for("home"))

    # obtener archivos de static/portadas
    portadas_dir = os.path.join(app.static_folder, "portadas")
    portadas = []
    if os.path.exists(portadas_dir):
        portadas = sorted([f for f in os.listdir(portadas_dir)
                           if f.lower().endswith(('.png', '.jpg', '.jpeg', '.webp'))])

    if request.method == "POST":
        isbn = request.form.get("isbn", "").strip()
        titulo = request.form.get("titulo", "").strip()
        autor = request.form.get("autor", "").strip()
        categoria = request.form.get("categoria", "").strip()
        portada = request.form.get("portada") or None  # ahora viene del select

        nuevo_id = str(max([int(l.id) for l in sistema.libros] + [0]) + 1)

        nuevo = Libro(
            id=nuevo_id,
            isbn=isbn,
            titulo=titulo,
            autor=autor,
            categoria=categoria,
            portada=portada,
            disponibilidad=True
        )

        sistema.libros.append(nuevo)
        try:
            sistema.repositorioDeLibros.guardarTodos(sistema.libros)
        except Exception:
            pass

        flash("Libro agregado al catálogo.")
        return redirect(url_for("admin_catalogo"))

    return render_template("admin_catalogo_nuevo.html", usuario=usuario, portadas=portadas)


# ---------- ADMIN - Editar libro ----------
@app.route('/admin/catalogo/editar/<id_libro>', methods=['GET', 'POST'])
def admin_catalogo_editar(id_libro):
    usuario = cargar_usuario_por_sesion()
    if not usuario or getattr(usuario, "rol", "") != "bibliotecario":
        flash("Acceso restringido.")
        return redirect(url_for("home"))

    libro = sistema.buscarLibroPorId(id_libro)
    if not libro:
        flash("Libro no encontrado.")
        return redirect(url_for("admin_catalogo"))

    # obtener lista de portadas
    portadas_dir = os.path.join(app.static_folder, "portadas")
    portadas = []
    if os.path.exists(portadas_dir):
        portadas = sorted([f for f in os.listdir(portadas_dir)
                           if f.lower().endswith(('.png', '.jpg', '.jpeg', '.webp'))])

    if request.method == "POST":
        libro.isbn = request.form.get("isbn", "").strip()
        libro.titulo = request.form.get("titulo", "").strip()
        libro.autor = request.form.get("autor", "").strip()
        libro.categoria = request.form.get("categoria", "").strip()
        portada = request.form.get("portada")
        libro.portada = portada or libro.portada

        try:
            sistema.repositorioDeLibros.guardarTodos(sistema.libros)
        except Exception:
            pass

        flash("Libro actualizado.")
        return redirect(url_for("admin_catalogo"))

    return render_template("admin_catalogo_editar.html", usuario=usuario, libro=libro, portadas=portadas)


# ---------- ADMIN - Borrar libro ----------
@app.route('/admin/catalogo/borrar/<id_libro>', methods=['POST'])
def admin_catalogo_borrar(id_libro):
    usuario = cargar_usuario_por_sesion()
    if not usuario or getattr(usuario, "rol", "") != "bibliotecario":
        flash("Acceso restringido.")
        return redirect(url_for("home"))

    libro = sistema.buscarLibroPorId(id_libro)
    if not libro:
        flash("No encontrado.")
        return redirect(url_for("admin_catalogo"))

    # remover todas las copias con ese id
    sistema.libros = [l for l in sistema.libros if str(l.id) != str(id_libro)]
    try:
        sistema.repositorioDeLibros.guardarTodos(sistema.libros)
    except Exception:
        pass

    flash("Libro eliminado del catálogo.")
    return redirect(url_for("admin_catalogo"))

# ----------------- ADMIN: Interfaz para prestar un libro -----------------
@app.route('/admin/prestar', methods=['GET', 'POST'])
def admin_prestar():
    usuario = cargar_usuario_por_sesion()
    if not usuario or getattr(usuario, "rol", "") != "bibliotecario":
        flash("Acceso restringido: solo bibliotecarios.")
        return redirect(url_for("home"))

    q_title = request.args.get("q_title", "").strip().lower()
    usuarios = getattr(sistema, "usuarios", [])
    reservas_act = [r for r in sistema.reservas if getattr(r, "estado", "activa") == "activa"]

    copias_disponibles = [l for l in sistema.libros if getattr(l, "disponibilidad", False)]
    if q_title:
        copias_filtradas = [c for c in copias_disponibles if q_title in (getattr(c, "titulo", "") or "").lower()]
    else:
        copias_filtradas = copias_disponibles

    # Helper local: existe préstamo activo sobre copia?
    def existe_prestamo_activo(id_libro):
        return any(p for p in getattr(sistema, "prestamos", []) if str(p.idLibro) == str(id_libro) and getattr(p, "estado", "activo") == "activo")

    if request.method == "POST":
        action = request.form.get("action")

        # -------------------------
        # 1) Crear préstamo desde una reserva activa (convertir reserva -> préstamo)
        # -------------------------
        if action == "from_reserva":
            reserva_id = request.form.get("reserva_id")
            if not reserva_id:
                flash("ID de reserva inválido.")
                return redirect(url_for("admin_prestar"))

            reserva = next((r for r in sistema.reservas if str(r.id) == str(reserva_id)), None)
            if not reserva:
                flash("Reserva no encontrada.")
                return redirect(url_for("admin_prestar"))

            copia = next((l for l in sistema.libros if str(l.id) == str(reserva.idLibro)), None)
            target_user = next((u for u in sistema.usuarios if str(u.codigo) == str(reserva.codigoUsuario)), None)

            if not copia:
                flash("La copia reservada no existe.")
                return redirect(url_for("admin_prestar"))
            if not target_user:
                flash("Usuario de la reserva no encontrado.")
                return redirect(url_for("admin_prestar"))

            # Comprueba si ya hay préstamo activo sobre esta copia
            if existe_prestamo_activo(copia.id):
                flash("Ya existe un préstamo activo sobre esta copia — no se puede crear uno nuevo.")
                return redirect(url_for("admin_prestar"))

            # Crear préstamo manualmente (siempre por el usuario objetivo)
            try:
                next_id = str(max([int(p.id) for p in sistema.vistaPrestamos if str(p.id).isdigit()] + [0]) + 1)
            except Exception:
                next_id = "1"
            fecha_inicio = datetime.now()
            fecha_fin = fecha_inicio + timedelta(days=14)

            nuevo = Prestamo(
                id=next_id,
                idLibro=copia.id,
                codigoUsuario=target_user.codigo,
                fechaInicio=fecha_inicio.isoformat(),
                fechaFin=fecha_fin.isoformat(),
                estado="activo"
            )

            sistema.vistaPrestamos.append(nuevo)
            copia.disponibilidad = False
            sistema.repositorioDePrestamos.guardarTodos(sistema.vistaPrestamos)
            sistema.repositorioDeLibros.guardarTodos(sistema.libros)

            # Eliminar la reserva (porque se convierte a préstamo)
            try:
                sistema.reservas.remove(reserva)
            except ValueError:
                pass

            # Persistir si existen repositorios
            try:
                if hasattr(sistema, "repositorioDePrestamos"):
                    sistema.repositorioDePrestamos.guardarTodos(sistema.vistaPrestamos)
            except Exception:
                pass
            try:
                if hasattr(sistema, "repositorioDeReservas"):
                    sistema.repositorioDeReservas.guardarTodos(sistema.reservas)
            except Exception:
                pass
            try:
                if hasattr(sistema, "repositorioDeLibros"):
                    sistema.repositorioDeLibros.guardarTodos(sistema.libros)
            except Exception:
                pass

            # Notificar al usuario (si helper existe)
            try:
                if hasattr(sistema, "crearNotificacion"):
                    sistema.crearNotificacion(target_user.codigo, f"Tu reserva del libro {copia.titulo} fue convertida en préstamo.")
            except Exception:
                pass

            flash("Préstamo creado correctamente desde la reserva.")
            return redirect(url_for("admin_prestar"))

        # -------------------------
        # 2) Prestar directo: copiar id_libro + codigo_usuario
        # -------------------------
        elif action == "direct":
            id_libro = request.form.get("id_libro") or request.form.get("selected_copy") or request.form.get("sel_copy_input")
            codigo_usuario = request.form.get("codigo_usuario")

            if not id_libro or not codigo_usuario:
                flash("Selecciona copia y usuario.")
                return redirect(url_for("admin_prestar"))

            copia = next((l for l in sistema.libros if str(l.id) == str(id_libro)), None)
            target_user = next((u for u in sistema.usuarios if str(u.codigo) == str(codigo_usuario)), None)

            if not copia:
                flash("Copia no encontrada.")
                return redirect(url_for("admin_prestar"))
            if not getattr(copia, "disponibilidad", False):
                flash("La copia seleccionada no está disponible.")
                return redirect(url_for("admin_prestar"))
            if not target_user:
                flash("Usuario no encontrado.")
                return redirect(url_for("admin_prestar"))

            # Evitar duplicados: si ya existe préstamo activo sobre esa copia, abortar.
            if existe_prestamo_activo(copia.id):
                flash("Ya existe un préstamo activo sobre esta copia — no se puede crear otro.")
                return redirect(url_for("admin_prestar"))

            # Evitar prestar si existe una reserva activa de OTRO usuario sobre esa copia
            reserva_existente = next((r for r in sistema.reservas if str(r.idLibro) == str(copia.id) and getattr(r, "estado", "activa") == "activa"), None)
            if reserva_existente and str(reserva_existente.codigoUsuario) != str(target_user.codigo):
                flash("Hay una reserva activa sobre esta copia por otra persona. Cancela la reserva primero o usa el flujo desde reservas.")
                return redirect(url_for("admin_prestar"))

            # Crear préstamo manualmente (no llamar a sistema.prestarLibro para evitar efectos secundarios que usen session)
            try:
                next_id = str(max([int(p.id) for p in sistema.vistaPrestamos if str(p.id).isdigit()] + [0]) + 1)
            except Exception:
                next_id = "1"
            fecha_inicio = datetime.now()
            fecha_fin = fecha_inicio + timedelta(days=14)

            nuevo = Prestamo(
                id=next_id,
                idLibro=copia.id,
                codigoUsuario=target_user.codigo,
                fechaInicio=fecha_inicio.isoformat(),
                fechaFin=fecha_fin.isoformat(),
                estado="activo"
            )

            sistema.vistaPrestamos.append(nuevo)
            copia.disponibilidad = False
            try:
                # notificar al usuario (usa codigoUsuario del prestamo)
                sistema.crearNotificacion(nuevo.codigoUsuario, f"Se ha registrado un préstamo: '{copia.titulo}' (id copia {copia.id}). Revisa Mis préstamos.")
            except Exception as e:
                print("ERROR al notificar préstamo:", e)

            # Si había reserva para el mismo usuario, eliminarla (ya recogió)
            try:
                reserva_usuario = next((r for r in list(sistema.reservas) if str(r.idLibro) == str(copia.id) and str(r.codigoUsuario) == str(target_user.codigo)), None)
                if reserva_usuario:
                    try:
                        sistema.reservas.remove(reserva_usuario)
                    except ValueError:
                        pass
            except Exception:
                pass

            # Persistir
            try:
                if hasattr(sistema, "repositorioDePrestamos"):
                    sistema.repositorioDePrestamos.guardarTodos(sistema.vistaPrestamos)
            except Exception:
                pass
            try:
                if hasattr(sistema, "repositorioDeLibros"):
                    sistema.repositorioDeLibros.guardarTodos(sistema.libros)
            except Exception:
                pass
            try:
                if hasattr(sistema, "repositorioDeReservas"):
                    sistema.repositorioDeReservas.guardarTodos(sistema.reservas)
            except Exception:
                pass

            # Notificar usuario
            try:
                if hasattr(sistema, "crearNotificacion"):
                    sistema.crearNotificacion(target_user.codigo, f"Se ha registrado un préstamo del libro {copia.titulo}.")
            except Exception:
                pass

            flash("Préstamo creado correctamente.")
            return redirect(url_for("admin_prestar"))

        else:
            flash("Acción inválida.")
            return redirect(url_for("admin_prestar"))


    # GET -> render: convertir datos para template
    reservas_info = []
    for r in reservas_act:
        libro = sistema.buscarLibroPorId(r.idLibro)
        user = next((u for u in sistema.usuarios if u.codigo == r.codigoUsuario), None)
        reservas_info.append({
            "id": r.id,
            "idLibro": r.idLibro,
            "titulo": libro.titulo if libro else "—",
            "isbn": libro.isbn if libro else "—",
            "usuarioNombre": user.nombre if user else "—",
            "usuarioEmail": user.email if user else "—",
            "codigoUsuario": r.codigoUsuario,
            "fechaReserva": getattr(r, "fechaReserva", None),
            "fechaVencimiento": getattr(r, "fechaVencimiento", None)
        })

    copias_info = []
    for c in copias_filtradas:
        copias_info.append({
            "id": c.id,
            "isbn": c.isbn,
            "titulo": c.titulo,
            "autor": c.autor,
            "portada": getattr(c, "portada", None),
            "disponibilidad": getattr(c, "disponibilidad", True)
        })

    usuarios_info = []
    for u in usuarios:
        usuarios_info.append({
            "codigo": u.codigo,
            "nombre": u.nombre,
            "email": getattr(u, "email", "")
        })

    return render_template(
        "admin_prestar.html",
        usuario=usuario,
        reservas=reservas_info,
        copias=copias_info,
        usuarios=usuarios_info,
        q_title=q_title
    )

# ----------------- ADMIN: Interfaz para cancelar préstamos -----------------
@app.route('/admin/cancelar_prestamo', methods=['GET', 'POST'])
def admin_cancelar_prestamo():
    usuario = cargar_usuario_por_sesion()
    if not usuario or getattr(usuario, "rol", "") != "bibliotecario":
        flash("Acceso restringido: solo bibliotecarios.")
        return redirect(url_for("home"))

    # listar prestamos activos
    prestamos_act = [p for p in sistema.vistaPrestamos if getattr(p, "estado", "activo") == "activo"]

    if request.method == "POST":
        prestamo_id = request.form.get("prestamo_id")
        if not prestamo_id:
            flash("Selecciona un préstamo.")
            return redirect(url_for("admin_cancelar_prestamo"))

        # intentar método existente
        if hasattr(sistema, "cancelarPrestamoPorId"):
            success = sistema.cancelarPrestamoPorId(prestamo_id)
        else:
            # fallback: buscar y eliminar/marcar
            prestamo = next((p for p in sistema.vistaPrestamos if str(p.id) == str(prestamo_id)), None)
            if not prestamo:
                success = False
            else:
                # liberar libro
                libro = next((l for l in sistema.libros if str(l.id) == str(prestamo.idLibro)), None)
                if libro:
                    libro.disponibilidad = True
                sistema.vistaPrestamos.remove(prestamo)
                try:
                    sistema.repositorioDePrestamos.guardarTodos(sistema.vistaPrestamos)
                except Exception:
                    pass
                try:
                    sistema.repositorioDeLibros.guardarTodos(sistema.libros)
                except Exception:
                    pass
                success = True

        flash("Préstamo cancelado/devuelto." if success else "No se pudo cancelar el préstamo.")
        return redirect(url_for("admin_cancelar_prestamo"))

    # GET: mostrar lista
    prestamos_info = []
    for p in prestamos_act:
        libro = sistema.buscarLibroPorId(p.idLibro)
        user = next((u for u in sistema.usuarios if u.codigo == p.codigoUsuario), None)
        prestamos_info.append({
            "id": p.id,
            "idLibro": p.idLibro,
            "titulo": libro.titulo if libro else "—",
            "isbn": libro.isbn if libro else "—",
            "usuarioNombre": user.nombre if user else "—",
            "usuarioEmail": user.email if user else "—",
            "codigoUsuario": p.codigoUsuario,
            "fechaInicio": getattr(p, "fechaInicio", None),
            "fechaFin": getattr(p, "fechaFin", None)
        })

    return render_template("admin_cancelar_prestamo.html", usuario=usuario, prestamos=prestamos_info)

if __name__ == "__main__":
    iniciar_notificador()
    app.run(debug=True)