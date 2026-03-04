# mslib.py
import csv
from datetime import datetime, timedelta
from typing import List, Optional
import os
import uuid
import sys
directorioData = "data"
rutaUsuarioscsv = os.path.join(directorioData, "usuarios.csv")
rutaLibroscsv = os.path.join(directorioData, "libros.csv")
rutaPrestamoscsv = os.path.join(directorioData, "prestamos.csv")
rutaReservacionescsv = os.path.join(directorioData, "reservas.csv")
rutaComentarioscsv = os.path.join(directorioData, "comentarios.csv")
rutaBuzonescsv = os.path.join(directorioData, "buzones.csv")
rutaVotoscsv = os.path.join(directorioData,"votosComentarios.csv")
rutaCursosCsv = os.path.join(directorioData,"Cursos.csv")
rutaValoracionesCsv = os.path.join(directorioData,"Valoraciones.csv")
class Notificacion:
    def __init__(self, id, codigoDestinatario, texto, fecha=None, leido=False):
        self.id = id
        self.codigoDestinatario = codigoDestinatario
        self.texto = texto
        # fecha puede venir como string iso o datetime
        if isinstance(fecha, str):
            self.fecha = datetime.fromisoformat(fecha)
        else:
            self.fecha = fecha or datetime.now()
        self.leido = bool(leido)

class Usuario:
    def __init__(self, nombre: str, email: str, codigo: str, password: str, rol: str):
        self.nombre = nombre
        self.email = email
        self.codigo = codigo
        self._password = password
        self.rol = rol
        self.buzon: List[Notificacion] = []
    
    def verificarPassword(self, password: str) -> bool:
        return self._password == password

    def modificarNombre(self, nuevoNombre):
        if nuevoNombre:
            self.nombre = nuevoNombre

    def modificarCorreo(self, nuevoCorreo):
        if nuevoCorreo:
            self.email = nuevoCorreo

    def modificarPassword(self, nuevaPassword):
        if nuevaPassword:
            self._password = nuevaPassword  

class Estudiante(Usuario):
    def __init__(self, nombre: str, email: str, codigo: str, password: str):
        super().__init__(nombre, email, codigo, password, rol="estudiante")
        self.cursos: List[str] = []          # almacenamos códigos de curso
        self.favoritos: List[str] = []       # almacenamos ISBNs
        self.listaDeseados: List[str] = []

    def agregarCurso(self, codigoCurso: str) -> bool:
        if codigoCurso not in self.cursos:
            self.cursos.append(codigoCurso)
            return True
        return False

    def quitarCurso(self, codigoCurso: str) -> bool:
        if codigoCurso in self.cursos:
            self.cursos.remove(codigoCurso)
            return True
        return False

class Bibliotecario(Usuario):
    def __init__(self, nombre: str, email: str, codigo: str, password: str):
        super().__init__(nombre, email, codigo, password, rol="bibliotecario")

class Curso:
    def __init__(self, codigo: str, nombre: str, ciclo: int):
        self.codigo = codigo
        self.nombre = nombre
        self.ciclo = ciclo

class Valoracion:
    def __init__(self, id, isbn, codigoUsuario, puntuacion, fecha=None):
        self.id = str(id)
        self.isbn = str(isbn)
        self.codigoUsuario = str(codigoUsuario)
        self.puntuacion = int(puntuacion)

        if fecha:
            if isinstance(fecha, str):
                self.fecha = datetime.fromisoformat(fecha)
            else:
                self.fecha = fecha
        else:
            self.fecha = datetime.now()

class Comentario:
    def __init__(self, id, isbn, codigoUsuario, usuarioNombre, texto, fecha, votosPositivos=0, votosNegativos=0):
        self.id = id
        self.isbn = isbn
        self.codigoUsuario = codigoUsuario
        self.usuarioNombre = usuarioNombre
        self.texto = texto
        self.fecha = fecha
        self.votosPositivos = int(votosPositivos)
        self.votosNegativos = int(votosNegativos)

    def voteUp(self):
        self.votosPositivos += 1
        return True

    def voteDown(self):
        self.votosNegativos += 1
        return True

class Libro:
    def __init__(self, id, isbn, titulo, autor, categoria, portada, disponibilidad=True):
        self.id = id
        self.isbn = isbn
        self.titulo = titulo
        self.autor = autor
        self.categoria = categoria
        self.portada = portada

        if isinstance(disponibilidad, str):
            self.disponibilidad = disponibilidad == "True"
        else:
            self.disponibilidad = bool(disponibilidad)

        self.valoracionPromedio = 0.0
    def establecerDisponible(self):
        if not self.disponibilidad:
            self.disponibilidad = True
            return True
        return False

    def establecerNoDisponible(self):
        if self.disponibilidad:
            self.disponibilidad = False
            return True
        return False

class Prestamo:
    def __init__(self, id, idLibro, codigoUsuario, fechaInicio=None, fechaFin=None,estado="activo", notificado_24h=False, notificado_3h=False, notificado_vencido=False):
        self.id = id
        self.idLibro = idLibro
        self.codigoUsuario = codigoUsuario
        self.fechaInicio = datetime.fromisoformat(fechaInicio) if isinstance(fechaInicio, str) else fechaInicio
        self.fechaFin = datetime.fromisoformat(fechaFin) if isinstance(fechaFin, str) else fechaFin
        self.estado = estado
        self.notificado_24h = notificado_24h
        self.notificado_3h = notificado_3h
        self.notificado_vencido = notificado_vencido

class Reservacion:
    def __init__(self, id, idLibro, codigoUsuario, fechaReserva=None, fechaVencimiento=None, estado="activa"):

        self.id = id
        self.idLibro = idLibro
        self.codigoUsuario = codigoUsuario

        # 🔹 SI vienen como string (desde CSV), convertir a datetime
        if isinstance(fechaReserva, str):
            self.fechaReserva = datetime.fromisoformat(fechaReserva)
        else:
            self.fechaReserva = fechaReserva

        if isinstance(fechaVencimiento, str):
            self.fechaVencimiento = datetime.fromisoformat(fechaVencimiento)
        else:
            self.fechaVencimiento = fechaVencimiento

        self.estado = estado

# -----------------------
# Repositorios CSV
# -----------------------
def crearDirectorioData():
    os.makedirs(directorioData, exist_ok=True)

class RepositorioDeUsuarios:
    HEADERS = ["codigo", "nombre", "email", "password", "rol", "cursos", "favoritos", "deseados"]

    def __init__(self, path=rutaUsuarioscsv):
        self.path = path
        crearDirectorioData()
        if not os.path.exists(self.path):
            with open(self.path, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(self.HEADERS)
                writer.writerow(["20230001", "Ana Perez", "ana@uni.edu", "1234", "estudiante", "INF101;MAT101", "978-1-1;978-2-2", ""])
                writer.writerow(["admin01", "Bib Admin", "bib@uni.edu", "admin", "bibliotecario", "", "", ""])

    def cargarTodos(self) -> List[Usuario]:
        users: List[Usuario] = []
        with open(self.path, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for r in reader:
                rol = r["rol"]
                if rol == "bibliotecario":
                    u = Bibliotecario(r["nombre"], r["email"], r["codigo"], r["password"])
                else:
                    u = Estudiante(r["nombre"], r["email"], r["codigo"], r["password"])
                    u.cursos = r["cursos"].split(";") if r.get("cursos") else []
                    u.favoritos = r["favoritos"].split(";") if r.get("favoritos") else []
                    u.listaDeseados = r["deseados"].split(";") if r.get("deseados") else []
                users.append(u)
        return users

    def guardarTodos(self, usuarios: List[Usuario]):
        with open(self.path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(self.HEADERS)
            for u in usuarios:
                if isinstance(u, Bibliotecario):
                    writer.writerow([u.codigo, u.nombre, u.email, u._password, "bibliotecario", "", "", ""])
                else:
                    cursos = ";".join(u.cursos)
                    favoritos = ";".join(u.favoritos)
                    deseados = ";".join(u.listaDeseados)
                    writer.writerow([u.codigo, u.nombre, u.email, u._password, "estudiante", cursos, favoritos, deseados])


class RepositorioDeLibros:
    HEADERS = ["id", "isbn", "titulo", "autor", "categoria", "portada", "disponibilidad"]

    def __init__(self, path=rutaLibroscsv):
        self.path = path
        crearDirectorioData()
        if not os.path.exists(self.path):
            with open(self.path, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(self.HEADERS)
                writer.writerow(["1", "978-1-1", "Algoritmos y estructura de datos para tontos", "Autor A", "BMA09", "algoritmos.jpg", "True"])
                writer.writerow(["2", "978-2-2", "Free BSD", "Autor B", "CBS02", "freebsd.jpg", "True"])

    def cargarTodos(self) -> List[Libro]:
        libros: List[Libro] = []
        with open(self.path, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for r in reader:
                libros.append(Libro(r["id"], r["isbn"], r["titulo"], r["autor"], r["categoria"],r["portada"], r["disponibilidad"]))
        return libros

    def guardarTodos(self, libros: List[Libro]):
        with open(self.path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(self.HEADERS)
            for b in libros:
                writer.writerow([b.id, b.isbn, b.titulo, b.autor, b.categoria,b.portada, str(b.disponibilidad)])



class RepositorioDeValoraciones:

    HEADERS = ["id", "isbn", "codigoUsuario", "puntuacion", "fecha"]

    def __init__(self, path=rutaValoracionesCsv):
        self.path = path
        self._asegurar_archivo()

    # ----------------------------------
    # Crear archivo si no existe
    # ----------------------------------
    def _asegurar_archivo(self):
        if not os.path.exists(self.path):
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            with open(self.path, mode="w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(self.HEADERS)

    # ----------------------------------
    # Cargar todas las valoraciones
    # ----------------------------------
    def cargarTodos(self):
        valoraciones = []

        with open(self.path, mode="r", newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)

            for row in reader:
                try:
                    v = Valoracion(
                        row["id"],
                        row["isbn"],
                        row["codigoUsuario"],
                        int(row["puntuacion"]),
                        row["fecha"]
                    )
                    valoraciones.append(v)
                except Exception as e:
                    print("Error cargando valoración:", e)

        return valoraciones

    # ----------------------------------
    # Guardar todas las valoraciones
    # ----------------------------------
    def guardarTodos(self, valoraciones):

        with open(self.path, mode="w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(self.HEADERS)

            for v in valoraciones:
                writer.writerow([
                    v.id,
                    v.isbn,
                    v.codigoUsuario,
                    v.puntuacion,
                    v.fecha.isoformat() if hasattr(v.fecha, "isoformat") else v.fecha
                ])

    # ----------------------------------
    # Agregar una sola valoración
    # ----------------------------------
    def agregar(self, valoracion):
        valoraciones = self.cargarTodos()
        valoraciones.append(valoracion)
        self.guardarTodos(valoraciones)

    # ----------------------------------
    # Obtener valoraciones por ISBN
    # ----------------------------------
    def obtenerPorIsbn(self, isbn):
        return [v for v in self.cargarTodos() if v.isbn == str(isbn)]

    # ----------------------------------
    # Obtener promedio por ISBN
    # ----------------------------------
    def promedioPorIsbn(self, isbn):
        isbn = str(isbn).strip()

        valoraciones = [
            v for v in self.cargarTodos()
            if str(v.isbn).strip() == isbn
        ]

        if not valoraciones:
            return 0.0

        promedio = sum(int(v.puntuacion) for v in valoraciones) / len(valoraciones)
        return round(promedio, 1)

class RepositorioDePrestamos:
    HEADERS = ["id", "idLibro", "codigoUsuario", "fechaInicio", "fechaFin", "estado", "notificado_24h", "notificado_3h", "notificado_vencido"]

    def __init__(self, path=rutaPrestamoscsv):
        self.path = path
        crearDirectorioData()
        if not os.path.exists(self.path):
            with open(self.path, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(self.HEADERS)

    def cargarTodos(self) -> List[Prestamo]:
        prestamos = []
        with open(self.path, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for r in reader:

                not24 = r.get("notificado_24h", "False").strip().lower() == "true"
                not3  = r.get("notificado_3h", "False").strip().lower() == "true"
                notv  = r.get("notificado_vencido", "False").strip().lower() == "true"

                prestamos.append(
                    Prestamo(
                        r["id"],
                        r.get("idLibro",""),
                        r.get("codigoUsuario",""),
                        r.get("fechaInicio"),
                        r.get("fechaFin"),
                        r.get("estado","activo"),
                        not24,
                        not3,
                        notv
                    )
                )
        return prestamos

    def guardarTodos(self, prestamos: List[Prestamo]):
        with open(self.path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(self.HEADERS)
            for p in prestamos:
                writer.writerow([
                    p.id,
                    p.idLibro,
                    p.codigoUsuario,
                    p.fechaInicio.isoformat() if hasattr(p, "fechaInicio") and hasattr(p.fechaInicio, "isoformat") else p.fechaInicio or "",
                    p.fechaFin.isoformat() if hasattr(p, "fechaFin") and hasattr(p.fechaFin, "isoformat") else p.fechaFin or "",
                    getattr(p, "estado", "activo"),
                    getattr(p, "notificado_24h", False),
                    getattr(p, "notificado_3h", False),
                    getattr(p, "notificado_vencido", False)
                ])


class RepositorioDeReservas:
    HEADERS = ["id", "idLibro", "codigoUsuario", "fechaReserva", "fechaVencimiento", "estado"]
    def __init__(self, path=rutaReservacionescsv):
        self.path = path
        crearDirectorioData()
        if not os.path.exists(self.path):
            with open(self.path, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(self.HEADERS)

    def cargarTodos(self) -> List[Reservacion]:
        reservas: List[Reservacion] = []

        with open(self.path, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)

            for r in reader:
                res = Reservacion(
                    r["id"],
                    r["idLibro"],
                    r["codigoUsuario"],
                    r.get("fechaReserva"),
                    r.get("fechaVencimiento"),
                    r.get("estado", "activa")
                )
                reservas.append(res)

        return reservas

    def guardarTodos(self, reservas: List[Reservacion]):
        with open(self.path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(self.HEADERS)
            for r in reservas:
                writer.writerow([
                    r.id,
                    r.idLibro,
                    r.codigoUsuario,
                    r.fechaReserva.isoformat() if r.fechaReserva else "",
                    r.fechaVencimiento.isoformat() if r.fechaVencimiento else "",
                    r.estado
                ])
# --- nuevo repositorio para comentarios (ahora incluye votos) ---
class RepositorioDeComentarios:
    HEADERS = ["id","isbn","codigoUsuario","usuarioNombre","texto","fecha","votosPositivos","votosNegativos"]

    def __init__(self, path=rutaComentarioscsv):
        self.path = path
        crearDirectorioData()
        if not os.path.exists(self.path):
            with open(self.path, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(self.HEADERS)

    def cargarTodos(self) -> List[Comentario]:
        comentarios = []
        if not os.path.exists(self.path):
            return comentarios
        with open(self.path, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for r in reader:
                comentarios.append(Comentario(
                    r["id"],
                    r["isbn"],
                    r["codigoUsuario"],
                    r["usuarioNombre"],
                    r["texto"],
                    r["fecha"],
                    r.get("votosPositivos", "0"),
                    r.get("votosNegativos", "0")
                ))
        return comentarios

    def guardarTodos(self, comentarios: List[Comentario]):
        with open(self.path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(self.HEADERS)
            for c in comentarios:
                writer.writerow([
                    c.id, c.isbn, c.codigoUsuario, c.usuarioNombre,
                    c.texto, c.fecha, str(c.votosPositivos), str(c.votosNegativos)
                ])


class RepositorioDeBuzones:
    HEADERS = ["id", "codigoDestinatario", "texto", "fecha", "leido"]

    def __init__(self, path=rutaBuzonescsv):
        self.path = path
        crearDirectorioData()
        if not os.path.exists(self.path):
            with open(self.path, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(self.HEADERS)

    def cargarTodos(self) -> List[Notificacion]:
        notifs = []
        with open(self.path, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for r in reader:
                n = Notificacion(r["id"], r["codigoDestinatario"], r["texto"], r.get("fecha"), r.get("leido", "False") == "True")
                notifs.append(n)
        return notifs

    def guardarTodos(self, notifs: List[Notificacion]):
        with open(self.path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(self.HEADERS)
            for n in notifs:
                fecha_iso = n.fecha.isoformat() if hasattr(n, "fecha") and n.fecha else ""
                writer.writerow([n.id, n.codigoDestinatario, n.texto, fecha_iso, "True" if n.leido else "False"])

class RepositorioDeVotos:
    HEADERS = ["idComentario","codigoUsuario","tipo"]

    def __init__(self, path=rutaVotoscsv):
        self.path = path
        crearDirectorioData()
        if not os.path.exists(self.path):
            with open(self.path, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(self.HEADERS)

    def cargarTodos(self):
        votos = []
        if not os.path.exists(self.path):
            return votos
        with open(self.path, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for r in reader:
                votos.append((r["idComentario"], r["codigoUsuario"], r["tipo"]))
        return votos

    def guardarTodos(self, votos):
        with open(self.path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(self.HEADERS)
            for idComentario, codigoUsuario, tipo in votos:
                writer.writerow([idComentario, codigoUsuario, tipo])

class RepositorioDeCursos:
    HEADERS = ["codigo", "nombre", "ciclo"]

    def __init__(self, path=rutaCursosCsv):
        self.path = path
        # crearDirectorioData() asumes que está definido en tu proyecto
        crearDirectorioData()
        if not os.path.exists(self.path):
            # archivo de ejemplo
            with open(self.path, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(self.HEADERS)
                writer.writerow(["BMA09", "Algoritmos y estructura de datos", "2"])
                writer.writerow(["CBS02", "Sistemas operativos", "2"])
                writer.writerow(["BMA01", "Cálculo diferencial I", "1"])

    def cargarTodos(self) -> List[Curso]:
        cursos: List[Curso] = []
        if not os.path.exists(self.path):
            return cursos
        with open(self.path, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for r in reader:
                # defensivo: si ciclo vacio -> 1
                ciclo = r.get("ciclo") or 1
                cursos.append(Curso(r["codigo"], r["nombre"], ciclo))
        return cursos

    def guardarTodos(self, cursos: List[Curso]):
        with open(self.path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(self.HEADERS)
            for c in cursos:
                writer.writerow([c.codigo, c.nombre, str(c.ciclo)])

# -----------------------
# Sistema (fachada)
# -----------------------
class LibreriaSistema:
    def __init__(self):
        # repositorios
        self.repositorioDeUsuarios = RepositorioDeUsuarios()
        self.repositorioDeLibros = RepositorioDeLibros()
        self.repositorioDePrestamos = RepositorioDePrestamos()
        self.repositorioDeReservas = RepositorioDeReservas()
        self.repositorioDeComentarios = RepositorioDeComentarios()
        self.repositorioDeBuzones = RepositorioDeBuzones()
        self.repositorioDeVotos = RepositorioDeVotos()
        self.repositorioDeCursos = RepositorioDeCursos()
        self.repositorioDeValoraciones = RepositorioDeValoraciones()

        # datos cargados en memoria (entidades)
        self.usuarios: List[Usuario] = self.repositorioDeUsuarios.cargarTodos()
        self.libros: List[Libro] = self.repositorioDeLibros.cargarTodos()
        self.vistaPrestamos: List[Prestamo] = self.repositorioDePrestamos.cargarTodos()
        self.reservas: List[Reservacion] = self.repositorioDeReservas.cargarTodos()
        self.comentarios = self.repositorioDeComentarios.cargarTodos()
        self.votos = self.repositorioDeVotos.cargarTodos()
        self.cursos = self.repositorioDeCursos.cargarTodos()
        self.valoraciones = self.repositorioDeValoraciones.cargarTodos()

        # Cargar buzones en los usuarios
        todas_notificaciones = self.repositorioDeBuzones.cargarTodos()
        for notif in todas_notificaciones:
            for u in self.usuarios:
                if u.codigo == notif.codigoDestinatario:
                    u.buzon.append(notif)

        self.usuarioActual: Optional[Usuario] = None

    # Autenticación
    def login(self, codigo: str, password: str) -> bool:
        for u in self.usuarios:
            if u.codigo == codigo and u.verificarPassword(password):
                self.usuarioActual = u
                print(f"Usuario autenticado: {u.nombre} ({u.rol})")
                return True
        return False
    
    def registrarUsuario(self, codigo: str, nombre: str, email: str, password: str) -> bool:
        # 🔹 Validar que código no exista
        for u in self.usuarios:
            if u.codigo == codigo:
                return False
        if u.email.lower() == email.lower():
            return False
        
        # 🔹 Crear SIEMPRE estudiante
        nuevo_usuario = Estudiante(nombre, email, codigo, password)
        # 🔹 Agregar a memoria
        self.usuarios.append(nuevo_usuario)

        # 🔹 Persistir en CSV
        self.repositorioDeUsuarios.guardarTodos(self.usuarios)
        return True



    

    def actualizarInformacionDeUsuario(self, codigo, nombre=None, correo=None, password=None, cursos=None):
        usuario = next((u for u in self.usuarios if u.codigo == codigo), None)
        if not usuario:
            return False
        if nombre is not None:
            usuario.modificarNombre(nombre)
        if correo is not None:
            usuario.modificarCorreo(correo)
        if password is not None:
            usuario.modificarPassword(password)
        if cursos is not None:
            usuario.cursos = cursos
        self.repositorioDeUsuarios.guardarTodos(self.usuarios)
        return True

    def logout(self):
        self.usuarioActual = None

    # Búsqueda en catálogo
    def buscarLibroPorTitulo(self, texto: str) -> List[Libro]:
        texto = texto.lower()
        return [b for b in self.libros if texto in b.titulo.lower()]

    def buscarLibroPorCurso(self, categoria: str) -> List[Libro]:
        cat = categoria.lower()
        return [b for b in self.libros if cat == b.categoria.lower()]

    def buscarLibroPorIsbn(self, isbn: str) -> Optional[Libro]:
        for b in self.libros:
            if b.isbn == isbn:
                return b
        return None

    def buscarLibroPorId(self, idLibro: str) -> Optional[Libro]:
        for b in self.libros:
            if b.id == idLibro:
                return b
        return None

    # Reservar libro
    def reservarLibro(self, idLibro, codigoUsuario):

        libro = next((l for l in self.libros if str(l.id) == str(idLibro)), None)

        if not libro:
            return False

        # 🔴 VALIDAR DISPONIBILIDAD
        if not getattr(libro, "disponibilidad", False):
            return False

        # 🔴 BLOQUEAR LIBRO
        libro.disponibilidad = False

        ahora = datetime.now()
        vencimiento = ahora + timedelta(hours=3)

        nueva_reserva = Reservacion(
            id=str(len(self.reservas) + 1),
            idLibro=idLibro,
            codigoUsuario=codigoUsuario,
            fechaReserva=ahora.isoformat(),
            fechaVencimiento=vencimiento.isoformat(),
            estado="activa"
        )

        self.reservas.append(nueva_reserva)

        # 🔴 GUARDAR TODO
        self.repositorioDeReservas.guardarTodos(self.reservas)
        self.repositorioDeLibros.guardarTodos(self.libros)

        return True

    def cancelarReservaPorId(self, idReserva):

        reserva = next(
            (r for r in self.reservas if str(r.id) == str(idReserva)),
            None
        )

        if not reserva:
            return False

        # 🔴 Liberar libro
        libro = next(
            (l for l in self.libros if str(l.id) == str(reserva.idLibro)),
            None
        )

        if libro:
            libro.disponibilidad = True

        # 🔴 Eliminar reserva de la lista
        self.reservas.remove(reserva)

        # 🔴 Guardar cambios
        self.repositorioDeReservas.guardarTodos(self.reservas)
        self.repositorioDeLibros.guardarTodos(self.libros)

        return True



    def prestarLibro(self, id_libro) -> bool:
        libro = self.buscarLibroPorId(id_libro)
        if not libro:
            return False
        # solo bibliotecario puede ejecutar: valida rol si lo tienes
        usuario_biblio = self.usuarioActual
        # buscar reserva existente de ese ejemplar (opcional)
        reserva = next((r for r in self.reservas if r.idLibro == id_libro and r.estado=="activa"), None)

        ahora = datetime.now()
        # Duración por defecto: 14 días (ajusta si quieres)
        fecha_fin = ahora + timedelta(days=7)
        nuevo_id = self._next_id(self.vistaPrestamos)

        # Si la reserva existe, asignamos préstamo al usuario que hizo la reserva; si no, debemos pasar codigoUsuario.
        codigo_usuario = reserva.codigoUsuario if reserva else usuario_biblio.codigo

        prestamo = Prestamo(
            nuevo_id,
            id_libro,
            codigo_usuario,
            fechaInicio=ahora.isoformat(),
            fechaFin=fecha_fin.isoformat(),
            estado="activo"
        )

        # persistir: añadir préstamo, marcar libro no disponible (si no lo estaba), eliminar reserva si la hubo
        self.vistaPrestamos.append(prestamo)
        if reserva:
            reserva.estado = "recogida"
            # opcional: eliminar de lista o mantener con estado
            self.repositorioDeReservas.guardarTodos(self.reservas)

        libro.establecerNoDisponible()
        self.repositorioDePrestamos.guardarTodos(self.vistaPrestamos)
        self.repositorioDeLibros.guardarTodos(self.libros)

        # Si quieres notificar al usuario que su préstamo fue activado:
        mensaje = f"El préstamo del libro {libro.titulo} ha sido activado. Fecha de devolución: {fecha_fin.strftime('%Y-%m-%d %H:%M')}."
        self.crearNotificacion(codigo_usuario, mensaje)

        return True

    def cancelarPrestamoPorId(self, idPrestamo):
        prestamo = next((p for p in self.vistaPrestamos if str(p.id) == str(idPrestamo)), None)
        if not prestamo:
            return False

        # liberar copia
        libro = next((l for l in self.libros if str(l.id) == str(prestamo.idLibro)), None)
        if libro:
            libro.disponibilidad = True

        prestamo.estado = "devuelto"

        # persistir
        try:
            self.repositorioDePrestamos.guardarTodos(self.vistaPrestamos)
        except Exception:
            pass
        try:
            self.repositorioDeLibros.guardarTodos(self.libros)
        except Exception:
            pass

        return True

    def agregarComentario(self, isbn, usuario,texto):
        nuevo = Comentario(
            id=str(uuid.uuid4()),
            isbn=isbn,
            codigoUsuario=usuario.codigo,
            usuarioNombre=usuario.nombre,
            texto=texto,
            fecha=datetime.today().strftime("%d/%m/%Y %H:%M"),
            votosPositivos=0,
            votosNegativos=0
        )

        self.comentarios.append(nuevo)
        self.repositorioDeComentarios.guardarTodos(self.comentarios)
        return True

    def votarComentario(self, idComentario: str, codigoUsuario: str, tipo: str) -> bool:
        # buscar comentario
        comentario = next((c for c in self.comentarios if c.id == idComentario), None)
        if not comentario:
            return False

        # no vota su propio comentario
        if comentario.codigoUsuario == codigoUsuario:
            return False

        # buscar voto previo del mismo usuario sobre ese comentario
        prev = next((v for v in self.votos if v[0] == idComentario and v[1] == codigoUsuario), None)

        if prev is None:
            # añadir voto nuevo
            self.votos.append((idComentario, codigoUsuario, tipo))
            if tipo == "up":
                comentario.votosPositivos += 1
            else:
                comentario.votosNegativos += 1

        else:
            prev_tipo = prev[2]
            if prev_tipo == tipo:
                # quitar (toggle)
                self.votos = [v for v in self.votos if not (v[0] == idComentario and v[1] == codigoUsuario)]
                if tipo == "up":
                    comentario.votosPositivos = max(0, comentario.votosPositivos - 1)
                else:
                    comentario.votosNegativos = max(0, comentario.votosNegativos - 1)
            else:
                # cambiar voto
                # actualizar registro
                self.votos = [
                    (v0, v1, tipo if (v0 == idComentario and v1 == codigoUsuario) else v2)
                    for (v0, v1, v2) in self.votos
                ]
                if tipo == "up":
                    comentario.votosPositivos += 1
                    comentario.votosNegativos = max(0, comentario.votosNegativos - 1)
                else:
                    comentario.votosNegativos += 1
                    comentario.votosPositivos = max(0, comentario.votosPositivos - 1)

        # persistir cambios
        self.repositorioDeComentarios.guardarTodos(self.comentarios)
        self.repositorioDeVotos.guardarTodos(self.votos)
        return True
    
    def obtenerComentariosPorIsbn(self, isbn):
        return [c for c in self.comentarios if c.isbn == isbn]

    def _next_id(self, lista):
        if not lista:
            return "1"
        try:
            return str(max(int(x.id) for x in lista if str(x.id).isdigit()) + 1)
        except Exception:
            return str(len(lista) + 1)

    def crearNotificacion(self, codigoDestinatario: str, texto: str) -> bool:
        """
        Crea y persiste una notificación para el usuario.
        Retorna True si fue creada y guardada correctamente.
        """
        try:
            # generar id (uuid compacto)
            nid = str(uuid.uuid4())
            n = Notificacion(nid, codigoDestinatario, texto, datetime.now(), False)

            # asegurarnos que la lista existe
            if not hasattr(self, "buzones") or self.buzones is None:
                # si el repositorio existe, cargamos todo
                if hasattr(self, "repositorioDeBuzones"):
                    try:
                        self.buzones = self.repositorioDeBuzones.cargarTodos()
                    except Exception:
                        self.buzones = []
                else:
                    self.buzones = []

            self.buzones.append(n)

            # persistir
            if hasattr(self, "repositorioDeBuzones"):
                try:
                    self.repositorioDeBuzones.guardarTodos(self.buzones)
                except Exception as e:
                    print("ERROR persistiendo buzón:", e)
                    return False

            # debug
            print(f"NOTIFICACION CREADA -> to={codigoDestinatario} text='{texto}' id={nid}")
            return True
        except Exception as e:
            print("ERROR _crear_notificacion:", e)
            return False

    def notificarFechasDeVencimientos(self):

        ahora = datetime.now()
        changed = False

        # Recargar préstamos desde CSV
        self.vistaPrestamos = self.repositorioDePrestamos.cargarTodos()

        for p in self.vistaPrestamos:

            # Validar estado y fecha
            if p.estado != "activo" or not p.fechaFin:
                continue

            # Parsear fecha
            try:
                fecha_fin = (
                    p.fechaFin
                    if isinstance(p.fechaFin, datetime)
                    else datetime.fromisoformat(str(p.fechaFin).strip())
                )
            except Exception as e:
                print(f"ERROR fechaFin id={p.id}: {e}")
                continue

            restante = fecha_fin - ahora

            print(
                f"PREST id={p.id} restante_horas={restante.total_seconds()/3600:.2f} "
                f"not24={p.notificado_24h} "
                f"not3={p.notificado_3h} "
                f"notv={p.notificado_vencido}"
            )

            # 24 HORAS
            if restante <= timedelta(hours=24) and restante > timedelta(hours=3) and not p.notificado_24h:

                print(f" -> NOTIFICACION 24H id={p.id}")

                libro = self.buscarLibroPorId(p.idLibro)
                mensaje = (
                    f"Quedan 24 horas para devolver el libro {libro.titulo}."
                    if libro else
                    "Quedan 24 horas para devolver tu préstamo."
                )

                self.crearNotificacion(p.codigoUsuario, mensaje)

                p.notificado_24h = True
                changed = True

            # 3 HORAS
            if restante <= timedelta(hours=3) and restante > timedelta(seconds=0) and not p.notificado_3h:

                print(f" -> NOTIFICACION 3H id={p.id}")

                libro = self.buscarLibroPorId(p.idLibro)
                mensaje = (
                    f"Quedan 3 horas para devolver el libro {libro.titulo}."
                    if libro else
                    "Quedan 3 horas para devolver tu préstamo."
                )

                self.crearNotificacion(p.codigoUsuario, mensaje)

                p.notificado_3h = True
                changed = True

            # VENCIDO
            if restante <= timedelta(seconds=0) and not p.notificado_vencido:

                print(f" -> NOTIFICACION VENCIDO id={p.id}")

                libro = self.buscarLibroPorId(p.idLibro)
                mensaje = (
                    f"Tu préstamo del libro {libro.titulo if libro else p.idLibro} ha vencido."
                )

                self.crearNotificacion(p.codigoUsuario, mensaje)

                p.notificado_vencido = True
                p.estado = "vencido"
                changed = True

        # Guardar cambios solo si hubo modificaciones
        if changed:
            print("GUARDANDO CAMBIOS EN CSV")
            self.repositorioDePrestamos.guardarTodos(self.vistaPrestamos)

    def prestarLibroDesdeReserva(self, idReserva) -> bool:
        reserva = next((r for r in self.reservas if str(r.id) == str(idReserva)), None)
        if not reserva:
            return False
        copia = next((l for l in self.libros if str(l.id) == str(reserva.idLibro)), None)
        usuario = next((u for u in self.usuarios if str(u.codigo) == str(reserva.codigoUsuario)), None)
        if not copia or not usuario:
            return False

        # crear prestamo igual que en nuestro fallback (usa tu clase Prestamo real)
        from datetime import datetime, timedelta
        now = datetime.now()
        due = now + timedelta(days=14)
        next_id = str(max([int(p.id) for p in self.vistaPrestamos if str(p.id).isdigit()] + [0]) + 1)
        nuevo = Prestamo(next_id, copia.id, usuario.codigo, now.isoformat(), due.isoformat(), "activo")

        self.vistaPrestamos.append(nuevo)
        copia.disponibilidad = False
        # eliminar reserva
        try:
            self.reservas.remove(reserva)
        except ValueError:
            pass

        # persistir
        try:
            self.repositorioDePrestamos.guardarTodos(self.vistaPrestamos)
        except Exception:
            pass
        try:
            self.repositorioDeReservas.guardarTodos(self.reservas)
        except Exception:
            pass
        try:
            self.repositorioDeLibros.guardarTodos(self.libros)
        except Exception:
            pass

        # notificar
        try:
            self.crearNotificacion(usuario.codigo, f"Tu reserva del libro {copia.titulo} fue convertida en préstamo.")
        except Exception:
            pass

        return True