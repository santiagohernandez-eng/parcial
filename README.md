# Proyecto BD2 - Sistema de Ventas, Pedidos, Productos y Terceros

Sistema completo con **Backend Flask**, **Base de Datos MySQL 8.0** y **Frontend Web Interactivo** integrado en contenedores con **Docker Compose**.

---

## 🚀 Cómo ejecutar con Docker

1. **Abrir la terminal** en la carpeta del proyecto:
   ```bash
   cd "C:\Users\DELL\.gemini\antigravity\scratch\proyecto_bd2"
   ```

2. **Construir y levantar los contenedores**:
   ```bash
   docker compose up -d --build
   ```

3. **Acceder a la aplicación**:
   - **Frontend & Backend**: Abre tu navegador en [http://localhost:5000](http://localhost:5000)
   - **Base de Datos MySQL (Externa / DBeaver / Workbench)**: `localhost:3307` (Usuario: `root`, Contraseña: `root`, Base de datos: `erp_bd2`)

4. **Para detener los contenedores**:
   ```bash
   docker compose down
   ```

---

## 🐳 ¿Cómo se agrega la Base de Datos a Docker?

Para que Docker cree e inicialice automáticamente tu base de datos con tus tablas, triggers y datos iniciales, se utiliza el directorio especial de la imagen oficial de MySQL:

```
/docker-entrypoint-initdb.d/
```

### 1. El mapeo en `docker-compose.yml`
En el servicio `mysql_bd_2` se monta tu script local `.sql` hacia esa carpeta del contenedor:

```yaml
volumes:
  - ./db/init.sql:/docker-entrypoint-initdb.d/init.sql
  - mysql_data:/var/lib/mysql
```

Cuando el contenedor de MySQL inicia por primera vez, detecta que la carpeta de datos está vacía y ejecuta automáticamente todos los scripts `.sql` que encuentre en `/docker-entrypoint-initdb.d/`.

### 2. Reiniciar la base de datos desde cero (si haces cambios en `init.sql`)
Si modificas `db/init.sql` y quieres que Docker vuelva a ejecutarlo, debes borrar el volumen persistente anterior:
```bash
docker compose down -v
docker compose up -d --build
```
> El flag `-v` elimina el volumen `mysql_data`, forzando a MySQL a recrear la base de datos con el nuevo `init.sql`.

### 3. Cargar un script SQL directamente en un contenedor activo
Si el contenedor ya está corriendo y quieres cargar o actualizar datos sin reiniciar:
```bash
docker exec -i mysql_bd_2 mysql -u root -proot erp_bd2 < ./db/init.sql
```

---

## 🌐 Métodos HTTP para comunicarse con el Servidor

| Método | Propósito | Implementación en este Proyecto |
| :--- | :--- | :--- |
| **GET** | Extraer / consultar información del servidor (Base de Datos). | `GET /api/productos/`, `GET /api/terceros/`, `GET /api/ventas/`, `GET /api/pedidos/` |
| **POST** | Enviar información nueva para crear un registro. | `POST /api/productos/`, `POST /api/terceros/`, `POST /api/ventas/` (Maestro-Detalle), `POST /api/pedidos/` |
| **PUT** | Actualizar o modificar un registro completo por su ID. | `PUT /api/productos/<id>`, `PUT /api/terceros/<id>` |
| **PATCH** | Actualizar únicamente un campo específico de un registro. | Actualización parcial sin sobreescribir el resto de atributos. |
| **DELETE** | Eliminar un registro. Puede ser físico (*Hard Delete*) o lógico (*Soft Delete*). | `DELETE /api/productos/<id>` y `DELETE /api/terceros/<id>` realizan **Soft Delete** cambiando `estado = 0`. |

---

## 📁 Estructura del Proyecto

```
proyecto_bd2/
├── backend/
│   ├── routes/
│   │   ├── __init__.py
│   │   ├── productos.py   # Rutas GET, POST, PUT, DELETE de productos
│   │   ├── terceros.py    # Rutas GET, POST, PUT, DELETE de clientes/proveedores
│   │   ├── ventas.py      # Rutas GET, POST (Maestro-Detalle con transacción)
│   │   ├── pedidos.py     # Rutas GET, POST (Maestro-Detalle con transacción)
│   │   └── usuarios.py    # Rutas GET de usuarios para selección
│   ├── static/            # Archivos estáticos
│   ├── templates/
│   │   └── index.html     # Frontend interactivo para Ventas, Pedidos, Productos y Terceros
│   ├── app.py             # Aplicación Flask
│   ├── config.py          # Conexión directa a MySQL sin ORM
│   ├── Dockerfile         # Imagen Docker del Backend
│   └── requirements.txt   # Dependencias de Python
├── db/
│   └── init.sql           # Tablas, triggers de stock/totales y datos iniciales
├── docker-compose.yml     # Orquestación de MySQL 8.0 y Flask
└── README.md
```
