import os
import time
from werkzeug.utils import secure_filename
from flask import Blueprint, jsonify, request, current_app
from mysql.connector import Error
from config import get_db_connection

productos_bp = Blueprint('productos', __name__, url_prefix='/api/productos')

EXTENSIONES_PERMITIDAS = {'png', 'jpg', 'jpeg', 'webp', 'gif'}

def archivo_permitido(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in EXTENSIONES_PERMITIDAS

@productos_bp.route('/', methods=['GET'])
def obtener_productos():
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        sql = "SELECT id_producto, nombre, cantidad_stock, nivel_minimo, precioCompra, precioVenta, tarifa_iva, estado, imagen FROM productos WHERE estado = 1"
        params = []

        nombre = request.args.get('nombre')
        if nombre and nombre.strip():
            sql += " AND nombre LIKE %s"
            params.append(f"%{nombre.strip()}%")

        cursor.execute(sql, tuple(params))
        productos = cursor.fetchall()
        for p in productos:
            if p.get('precioCompra') is not None:
                p['precioCompra'] = float(p['precioCompra'])
            if p.get('precioVenta') is not None:
                p['precioVenta'] = float(p['precioVenta'])
            if p.get('tarifa_iva') is not None:
                p['tarifa_iva'] = float(p['tarifa_iva'])
        return jsonify(productos), 200
    except Error as err:
        return jsonify({"error_db": err.msg, "codigo": err.errno}), 500
    except Exception as err:
        return jsonify({"error": str(err)}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

@productos_bp.route('/', methods=['POST'])
def crear_producto():
    datos = request.json
    if not datos or 'nombre' not in datos:
        return jsonify({"error": "El campo 'nombre' es obligatorio."}), 400

    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        sql = """
        INSERT INTO productos (nombre, cantidad_stock, nivel_minimo, precioCompra, precioVenta, tarifa_iva)
        VALUES (%s, %s, %s, %s, %s, %s)
        """
        valores = (
            datos['nombre'],
            datos.get('cantidad_stock', 0),
            datos.get('nivel_minimo', 0),
            datos.get('precioCompra', 0.0),
            datos.get('precioVenta', 0.0),
            datos.get('tarifa_iva', 0.0)
        )
        cursor.execute(sql, valores)
        conn.commit()
        id_nuevo = cursor.lastrowid
        return jsonify({"mensaje": "Producto creado con éxito", "id_producto": id_nuevo}), 201
    except Error as err:
        if conn:
            conn.rollback()
        return jsonify({"error": f"Error en BD: {err.msg}"}), 500
    except Exception as e:
        if conn:
            conn.rollback()
        return jsonify({"error": "Error interno del servidor"}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

@productos_bp.route('/<int:id_producto>', methods=['PUT'])
def actualizar_producto(id_producto):
    datos = request.json
    if not datos or 'nombre' not in datos:
        return jsonify({"error": "El campo 'nombre' es obligatorio."}), 400

    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        sql = """
        UPDATE productos
        SET nombre = %s,
            cantidad_stock = %s,
            nivel_minimo = %s,
            precioCompra = %s,
            precioVenta = %s,
            tarifa_iva = %s
        WHERE id_producto = %s
        """
        valores = (
            datos['nombre'],
            datos.get('cantidad_stock', 0),
            datos.get('nivel_minimo', 0),
            datos.get('precioCompra', 0.0),
            datos.get('precioVenta', 0.0),
            datos.get('tarifa_iva', 0.0),
            id_producto
        )
        cursor.execute(sql, valores)
        conn.commit()
        if cursor.rowcount == 0:
            return jsonify({"mensaje": "No se encontraron cambios o el producto no existe."}), 404
        return jsonify({"mensaje": f"Producto {id_producto} actualizado correctamente."}), 200
    except Error as err:
        if conn:
            conn.rollback()
        return jsonify({"error_db": err.msg, "codigo": err.errno}), 400
    except Exception as e:
        if conn:
            conn.rollback()
        return jsonify({"error": "Error interno del servidor"}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

@productos_bp.route('/<int:id_producto>', methods=['DELETE'])
def eliminar_producto(id_producto):
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        sql = "UPDATE productos SET estado = 0 WHERE id_producto = %s"
        cursor.execute(sql, (id_producto,))
        conn.commit()
        if cursor.rowcount == 0:
            return jsonify({"error": "Producto no encontrado o ya inactivo."}), 404
        return jsonify({"mensaje": f"Producto {id_producto} inactivado correctamente."}), 200
    except Error as err:
        if conn:
            conn.rollback()
        return jsonify({"error_db": err.msg, "codigo": err.errno}), 400
    except Exception as e:
        if conn:
            conn.rollback()
        return jsonify({"error": "Error interno del servidor"}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

@productos_bp.route('/<int:id_producto>/imagen', methods=['POST'])
def subir_imagen_producto(id_producto):
    if 'imagen' not in request.files:
        return jsonify({"error": "No se envió ningún archivo con la clave 'imagen'."}), 400

    archivo = request.files['imagen']
    if not archivo or archivo.filename == '':
        return jsonify({"error": "No se seleccionó ningún archivo."}), 400

    if not archivo_permitido(archivo.filename):
        return jsonify({"error": "Formato no permitido. Solo se aceptan: png, jpg, jpeg, webp, gif."}), 400

    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute("SELECT id_producto FROM productos WHERE id_producto = %s AND estado = 1", (id_producto,))
        if not cursor.fetchone():
            return jsonify({"error": f"Producto #{id_producto} no encontrado o inactivo."}), 404

        nombre_seguro = secure_filename(archivo.filename)
        extension = nombre_seguro.rsplit('.', 1)[1].lower()
        nombre_final = f"prod_{id_producto}_{int(time.time())}.{extension}"

        directorio_subidas = os.path.join(current_app.static_folder or 'static', 'uploads', 'productos')
        os.makedirs(directorio_subidas, exist_ok=True)

        ruta_fisica = os.path.join(directorio_subidas, nombre_final)
        archivo.save(ruta_fisica)

        ruta_relativa = f"/static/uploads/productos/{nombre_final}"

        try:
            cursor.execute("UPDATE productos SET imagen = %s WHERE id_producto = %s", (ruta_relativa, id_producto))
        except Error as err:
            if "Unknown column 'imagen'" in str(err) or err.errno == 1054:
                cursor.execute("ALTER TABLE productos ADD COLUMN imagen VARCHAR(255) DEFAULT NULL")
                cursor.execute("UPDATE productos SET imagen = %s WHERE id_producto = %s", (ruta_relativa, id_producto))
            else:
                raise err

        conn.commit()
        return jsonify({
            "mensaje": "Fotografía subida y vinculada con éxito",
            "id_producto": id_producto,
            "ruta_imagen": ruta_relativa
        }), 200

    except Error as err:
        if conn:
            conn.rollback()
        return jsonify({"error_db": err.msg, "codigo": err.errno}), 500
    except Exception as e:
        if conn:
            conn.rollback()
        return jsonify({"error": "Error interno del servidor"}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()
