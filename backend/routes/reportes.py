from flask import Blueprint, jsonify
from mysql.connector import Error
from config import get_db_connection

reportes_bp = Blueprint('reportes', __name__, url_prefix='/api/reportes')

@reportes_bp.route('/top-productos', methods=['GET'])
def top_productos():
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        sql = """
        SELECT
            p.id_producto,
            p.nombre,
            CAST(COALESCE(SUM(dv.cantidad), 0) AS UNSIGNED) AS total_unidades_vendidas,
            COALESCE(SUM(dv.cantidad * dv.precioUnitario), 0) AS total_ingresos
        FROM detalleventa dv
        INNER JOIN productos p ON dv.id_producto = p.id_producto
        INNER JOIN ventas v ON dv.id_venta = v.id_venta
        WHERE v.estado_venta != 'Anulado'
        GROUP BY p.id_producto, p.nombre
        ORDER BY total_unidades_vendidas DESC
        LIMIT 5;
        """
        cursor.execute(sql)
        rows = cursor.fetchall()
        for r in rows:
            r['total_unidades_vendidas'] = int(r.get('total_unidades_vendidas') or 0)
            r['total_ingresos'] = float(r.get('total_ingresos') or 0.0)
        return jsonify(rows), 200
    except Error as err:
        return jsonify({"error_db": err.msg, "codigo": err.errno}), 500
    except Exception as e:
        return jsonify({"error": "Error interno del servidor"}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

@reportes_bp.route('/inventario-critico', methods=['GET'])
def inventario_critico():
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        sql = """
        SELECT
            id_producto,
            nombre,
            cantidad_stock,
            nivel_minimo,
            (nivel_minimo - cantidad_stock) AS unidades_faltantes
        FROM productos
        WHERE estado = 1
          AND cantidad_stock <= nivel_minimo
        ORDER BY unidades_faltantes DESC;
        """
        cursor.execute(sql)
        rows = cursor.fetchall()
        return jsonify(rows), 200
    except Error as err:
        return jsonify({"error_db": err.msg, "codigo": err.errno}), 500
    except Exception as e:
        return jsonify({"error": "Error interno del servidor"}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

@reportes_bp.route('/ventas-mensuales', methods=['GET'])
def ventas_mensuales():
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        sql = """
        SELECT
            MONTH(fecha_venta) AS mes_numero,
            DATE_FORMAT(fecha_venta, '%M %Y') AS mes_nombre,
            COUNT(id_venta) AS total_ventas,
            COALESCE(SUM(total_venta), 0) AS total_ingresos
        FROM ventas
        WHERE YEAR(fecha_venta) = YEAR(CURDATE())
          AND estado_venta != 'Anulado'
        GROUP BY MONTH(fecha_venta), DATE_FORMAT(fecha_venta, '%M %Y')
        ORDER BY mes_numero ASC;
        """
        cursor.execute(sql)
        rows = cursor.fetchall()
        for r in rows:
            r['total_ingresos'] = float(r.get('total_ingresos') or 0.0)
            r['total_ventas'] = int(r.get('total_ventas') or 0)
        return jsonify(rows), 200
    except Error as err:
        return jsonify({"error_db": err.msg, "codigo": err.errno}), 500
    except Exception as e:
        return jsonify({"error": "Error interno del servidor"}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()
