from flask import Blueprint, jsonify, request
from mysql.connector import Error
from config import get_db_connection

terceros_bp = Blueprint('terceros', __name__, url_prefix='/api/terceros')

@terceros_bp.route('/', methods=['GET'])
def obtener_terceros():
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT id_tercero, nombre, correo, contacto, estado FROM terceros WHERE estado = 1;")
        return jsonify(cursor.fetchall()), 200
    except Exception as err:
        return jsonify({"error": str(err)}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

@terceros_bp.route('/', methods=['POST'])
def crear_tercero():
    datos = request.json
    if not datos or 'nombre' not in datos or 'correo' not in datos or 'contacto' not in datos:
        return jsonify({"error": "Los campos 'nombre', 'correo' y 'contacto' son obligatorios."}), 400

    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        sql = "INSERT INTO terceros (nombre, correo, contacto) VALUES (%s, %s, %s)"
        cursor.execute(sql, (datos['nombre'], datos['correo'], datos['contacto']))
        conn.commit()
        id_nuevo = cursor.lastrowid
        return jsonify({"mensaje": "Tercero creado con éxito", "id_tercero": id_nuevo}), 201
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

@terceros_bp.route('/<int:id_tercero>', methods=['PUT'])
def actualizar_tercero(id_tercero):
    datos = request.json
    if not datos or 'nombre' not in datos or 'correo' not in datos or 'contacto' not in datos:
        return jsonify({"error": "Los campos 'nombre', 'correo' y 'contacto' son obligatorios."}), 400

    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        sql = "UPDATE terceros SET nombre = %s, correo = %s, contacto = %s WHERE id_tercero = %s"
        cursor.execute(sql, (datos['nombre'], datos['correo'], datos['contacto'], id_tercero))
        conn.commit()
        if cursor.rowcount == 0:
            return jsonify({"mensaje": "No se encontraron cambios o el tercero no existe."}), 404
        return jsonify({"mensaje": f"Tercero {id_tercero} actualizado correctamente."}), 200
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

@terceros_bp.route('/<int:id_tercero>', methods=['DELETE'])
def eliminar_tercero(id_tercero):
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        sql = "UPDATE terceros SET estado = 0 WHERE id_tercero = %s"
        cursor.execute(sql, (id_tercero,))
        conn.commit()
        if cursor.rowcount == 0:
            return jsonify({"error": "Tercero no encontrado o ya inactivo."}), 404
        return jsonify({"mensaje": f"Tercero {id_tercero} inactivado correctamente."}), 200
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
