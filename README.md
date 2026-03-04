# 📚 MSLIB – Sistema Web de Biblioteca Académica

MSLIB es un sistema web desarrollado en **Python + Flask** que permite la gestión de una biblioteca académica con persistencia en archivos CSV.

El sistema implementa autenticación, reservas, préstamos, valoraciones, comentarios con votos, notificaciones automáticas y administración de catálogo.

---

## 🚀 Tecnologías utilizadas

- Python 3
- Flask
- CSV como sistema de persistencia
- Jinja2 (plantillas HTML)
- Bootstrap (interfaz)
- Programación Orientada a Objetos (POO)

---

## 🏗 Arquitectura del Sistema

El sistema está dividido en:

### 🔹 1. Capa de Modelos (mslib.py)

Contiene:

- Entidades del dominio
- Repositorios CSV
- Clase Fachada `LibreriaSistema`

### 🔹 2. Capa Web (main.py / app.py)

Contiene:

- Rutas Flask
- Controladores
- Manejo de sesión
- Renderizado de vistas

---

## 👥 Roles del sistema

### 🎓 Estudiante
- Iniciar sesión
- Editar perfil
- Reservar libros
- Ver préstamos
- Comentar libros
- Valorar libros
- Votar comentarios
- Recibir notificaciones

### 📚 Bibliotecario
- Administrar catálogo
- Gestionar reservas
- Convertir reservas en préstamos
- Cancelar préstamos
- Ver préstamos activos

---

## 📦 Estructura del Proyecto
