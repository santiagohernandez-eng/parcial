from flask import Blueprint, jsonify, request
from mysql.connector import Error
from config import get_db_connection
from routes.auth import login_requerido

ventas_bp = Blueprint('ventas', __name__, url_prefix='/api/ventas')

@ventas_bp.route('/', methods=['GET'])
def obtener_ventas():
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        sql = """
        SELECT v.id_venta, v.fecha_venta, v.total_venta, v.estado_venta,
               v.id_usuario, u.nombre AS nombre_usuario,
               v.id_tercero, t.nombre AS nombre_tercero
        FROM ventas v
        INNER JOIN usuarios u ON v.id_usuario = u.id_usuario
        INNER JOIN terceros t ON v.id_tercero = t.id_tercero
        ORDER BY v.id_venta DESC;
        """
        cursor.execute(sql)
        ventas = cursor.fetchall()
        for v in ventas:
            if v.get('fecha_venta'):
                v['fecha_venta'] = str(v['fecha_venta'])
            if v.get('total_venta') is not None:
                v['total_venta'] = float(v['total_venta'])
        return jsonify(ventas), 200
    except Exception as err:
        return jsonify({"error": str(err)}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

_trigger_ventas_verificado = False

def verificar_trigger_ventas(cursor, conn):
    global _trigger_ventas_verificado
    if _trigger_ventas_verificado:
        return
    try:
        cursor.execute("SELECT TRIGGER_NAME FROM information_schema.TRIGGERS WHERE TRIGGER_SCHEMA = DATABASE() AND TRIGGER_NAME = 'ventas_BEFORE_INSERT'")
        if not cursor.fetchone():
            cursor.execute("""
            CREATE TRIGGER ventas_BEFORE_INSERT
            BEFORE INSERT ON ventas
            FOR EACH ROW
            BEGIN
                DECLARE v_estado TINYINT;
                SELECT estado INTO v_estado FROM terceros WHERE id_tercero = NEW.id_tercero;
                IF v_estado = 0 OR v_estado IS NULL THEN
                    SIGNAL SQLSTATE '45000'
                    SET MESSAGE_TEXT = 'No se puede crear la venta: el cliente se encuentra inactivo en el sistema (Soft Delete).';
                END IF;
            END;
            """)
            conn.commit()
        _trigger_ventas_verificado = True
    except Exception:
        pass

@ventas_bp.route('/', methods=['POST'])
@login_requerido
def crear_venta():
    datos = request.json
    if not datos or 'id_tercero' not in datos or 'id_usuario' not in datos or 'detalles' not in datos:
        return jsonify({"error": "Faltan datos en la cabecera de la venta."}), 400

    if not isinstance(datos['detalles'], list) or len(datos['detalles']) == 0:
        return jsonify({"error": "La venta debe contener al menos un producto en los detalles."}), 400

    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        verificar_trigger_ventas(cursor, conn)

        estado_inicial = datos.get('estado_venta', 'Por Pagar')
        sql_venta = "INSERT INTO ventas (id_usuario, id_tercero, estado_venta) VALUES (%s, %s, %s)"
        cursor.execute(sql_venta, (datos['id_usuario'], datos['id_tercero'], estado_inicial))
        id_venta_generado = cursor.lastrowid

        sql_detalle = """
        INSERT INTO detalleventa (id_venta, id_producto, cantidad, precioUnitario, porcentaje_iva)
        VALUES (%s, %s, %s, %s, %s)
        """
        for item in datos['detalles']:
            if 'id_producto' not in item or 'cantidad' not in item or 'precioUnitario' not in item:
                raise ValueError("Estructura de producto inválida en los detalles.")

            valores_detalle = (
                id_venta_generado,
                item['id_producto'],
                item['cantidad'],
                item['precioUnitario'],
                item.get('porcentaje_iva', 0.0)
            )
            cursor.execute(sql_detalle, valores_detalle)

        conn.commit()
        return jsonify({"mensaje": "Venta registrada con éxito.", "id_venta": id_venta_generado}), 201
    except Error as err:
        if conn:
            conn.rollback()
        return jsonify({"error_db": err.msg, "codigo": err.errno}), 400
    except ValueError as ve:
        if conn:
            conn.rollback()
        return jsonify({"error": str(ve)}), 400
    except Exception as e:
        if conn:
            conn.rollback()
        return jsonify({"error": "Error interno del servidor"}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

@ventas_bp.route('/<int:id_venta>', methods=['GET'])
def obtener_venta_completa(id_venta):
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        sql_cabecera = """
        SELECT v.id_venta, v.fecha_venta, v.total_venta, v.estado_venta,
               v.id_usuario, u.nombre AS nombre_usuario,
               v.id_tercero, t.nombre AS nombre_tercero, t.contacto, t.correo
        FROM ventas v
        INNER JOIN usuarios u ON v.id_usuario = u.id_usuario
        INNER JOIN terceros t ON v.id_tercero = t.id_tercero
        WHERE v.id_venta = %s
        """
        cursor.execute(sql_cabecera, (id_venta,))
        venta = cursor.fetchone()
        if not venta:
            return jsonify({"error": f"Venta con ID {id_venta} no encontrada."}), 404

        if venta.get('fecha_venta'):
            venta['fecha_venta'] = str(venta['fecha_venta'])
        if venta.get('total_venta') is not None:
            venta['total_venta'] = float(venta['total_venta'])

        sql_detalles = """
        SELECT dv.id_detalle_venta, dv.id_producto, p.nombre AS nombre_producto,
               dv.cantidad, dv.precioUnitario, dv.subtotal, dv.porcentaje_iva
        FROM detalleventa dv
        INNER JOIN productos p ON dv.id_producto = p.id_producto
        WHERE dv.id_venta = %s
        """
        cursor.execute(sql_detalles, (id_venta,))
        detalles = cursor.fetchall()
        for d in detalles:
            if d.get('precioUnitario') is not None:
                d['precioUnitario'] = float(d['precioUnitario'])
            if d.get('subtotal') is not None:
                d['subtotal'] = float(d['subtotal'])
            if d.get('porcentaje_iva') is not None:
                d['porcentaje_iva'] = float(d['porcentaje_iva'])

        venta['detalles'] = detalles
        return jsonify(venta), 200
    except Error as err:
        return jsonify({"error_db": err.msg, "codigo": err.errno}), 500
    except Exception as e:
        return jsonify({"error": "Error interno del servidor"}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

@ventas_bp.route('/<int:id_venta>/anular', methods=['PUT'])
@login_requerido
def anular_venta(id_venta):
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute("SELECT estado_venta FROM ventas WHERE id_venta = %s", (id_venta,))
        venta = cursor.fetchone()
        if not venta:
            return jsonify({"error": f"Venta con ID {id_venta} no encontrada."}), 404

        cursor.execute(
            "UPDATE ventas SET estado_venta = 'Anulado' WHERE id_venta = %s",
            (id_venta,)
        )
        conn.commit()
        return jsonify({"mensaje": f"Venta {id_venta} anulada correctamente. El stock fue restituido por la base de datos."}), 200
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
