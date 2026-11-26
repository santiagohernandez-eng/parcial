from flask import Blueprint, jsonify, request
from mysql.connector import Error
from config import get_db_connection

pedidos_bp = Blueprint('pedidos', __name__, url_prefix='/api/pedidos')

@pedidos_bp.route('/', methods=['GET'])
def obtener_pedidos():
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        sql = """
        SELECT p.id_pedido, p.fecha_pedido, p.total_pedido, p.estado_pedido,
               p.id_usuario, u.nombre AS nombre_usuario,
               p.id_tercero, t.nombre AS nombre_tercero
        FROM pedidos p
        INNER JOIN usuarios u ON p.id_usuario = u.id_usuario
        INNER JOIN terceros t ON p.id_tercero = t.id_tercero
        ORDER BY p.id_pedido DESC;
        """
        cursor.execute(sql)
        pedidos = cursor.fetchall()
        for p in pedidos:
            if p.get('fecha_pedido'):
                p['fecha_pedido'] = str(p['fecha_pedido'])
            if p.get('total_pedido') is not None:
                p['total_pedido'] = float(p['total_pedido'])
        return jsonify(pedidos), 200
    except Exception as err:
        return jsonify({"error": str(err)}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

_trigger_pedidos_verificado = False

def verificar_trigger_pedidos(cursor, conn):
    global _trigger_pedidos_verificado
    if _trigger_pedidos_verificado:
        return
    try:
        cursor.execute("SELECT TRIGGER_NAME FROM information_schema.TRIGGERS WHERE TRIGGER_SCHEMA = DATABASE() AND TRIGGER_NAME = 'pedidos_BEFORE_INSERT'")
        if not cursor.fetchone():
            cursor.execute("""
            CREATE TRIGGER pedidos_BEFORE_INSERT
            BEFORE INSERT ON pedidos
            FOR EACH ROW
            BEGIN
                DECLARE v_estado TINYINT;
                SELECT estado INTO v_estado FROM terceros WHERE id_tercero = NEW.id_tercero;
                IF v_estado = 0 OR v_estado IS NULL THEN
                    SIGNAL SQLSTATE '45000'
                    SET MESSAGE_TEXT = 'No se puede crear el pedido: el proveedor se encuentra inactivo en el sistema (Soft Delete).';
                END IF;
            END;
            """)
            conn.commit()
        _trigger_pedidos_verificado = True
    except Exception:
        pass

@pedidos_bp.route('/', methods=['POST'])
def crear_pedido():
    datos = request.json
    if not datos or 'id_tercero' not in datos or 'id_usuario' not in datos or 'detalles' not in datos:
        return jsonify({"error": "Faltan datos en la cabecera del pedido."}), 400

    if not isinstance(datos['detalles'], list) or len(datos['detalles']) == 0:
        return jsonify({"error": "El pedido debe contener al menos un producto en los detalles."}), 400

    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        verificar_trigger_pedidos(cursor, conn)

        sql_pedido = "INSERT INTO pedidos (id_usuario, id_tercero) VALUES (%s, %s)"
        cursor.execute(sql_pedido, (datos['id_usuario'], datos['id_tercero']))
        id_pedido_generado = cursor.lastrowid

        sql_detalle = """
        INSERT INTO detallepedido (id_pedido, id_producto, cantidad, precioUnitario)
        VALUES (%s, %s, %s, %s)
        """
        for item in datos['detalles']:
            if 'id_producto' not in item or 'cantidad' not in item or 'precioUnitario' not in item:
                raise ValueError("Estructura de producto inválida en los detalles.")

            valores_detalle = (
                id_pedido_generado,
                item['id_producto'],
                item['cantidad'],
                item['precioUnitario']
            )
            cursor.execute(sql_detalle, valores_detalle)

        conn.commit()
        return jsonify({"mensaje": "Pedido registrado con éxito.", "id_pedido": id_pedido_generado}), 201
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

@pedidos_bp.route('/<int:id_pedido>', methods=['GET'])
def obtener_pedido_completo(id_pedido):
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        sql_cabecera = """
        SELECT p.id_pedido, p.fecha_pedido, p.total_pedido, p.estado_pedido,
               p.id_usuario, u.nombre AS nombre_usuario,
               p.id_tercero, t.nombre AS nombre_tercero, t.contacto, t.correo
        FROM pedidos p
        INNER JOIN usuarios u ON p.id_usuario = u.id_usuario
        INNER JOIN terceros t ON p.id_tercero = t.id_tercero
        WHERE p.id_pedido = %s
        """
        cursor.execute(sql_cabecera, (id_pedido,))
        pedido = cursor.fetchone()
        if not pedido:
            return jsonify({"error": f"Pedido con ID {id_pedido} no encontrado."}), 404

        if pedido.get('fecha_pedido'):
            pedido['fecha_pedido'] = str(pedido['fecha_pedido'])
        if pedido.get('total_pedido') is not None:
            pedido['total_pedido'] = float(pedido['total_pedido'])

        sql_detalles = """
        SELECT dp.id_detalle_pedido, dp.id_producto, p.nombre AS nombre_producto,
               dp.cantidad, dp.precioUnitario, dp.subtotal
        FROM detallepedido dp
        INNER JOIN productos p ON dp.id_producto = p.id_producto
        WHERE dp.id_pedido = %s
        """
        cursor.execute(sql_detalles, (id_pedido,))
        detalles = cursor.fetchall()
        for d in detalles:
            if d.get('precioUnitario') is not None:
                d['precioUnitario'] = float(d['precioUnitario'])
            if d.get('subtotal') is not None:
                d['subtotal'] = float(d['subtotal'])

        pedido['detalles'] = detalles
        return jsonify(pedido), 200
    except Error as err:
        return jsonify({"error_db": err.msg, "codigo": err.errno}), 500
    except Exception as e:
        return jsonify({"error": "Error interno del servidor"}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()
