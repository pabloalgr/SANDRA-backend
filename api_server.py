#!/usr/bin/env python3
"""
API Server - Servidor HTTP y WebSocket para el sistema S.A.N.D.R.A.
Proporciona endpoints REST y comunicación en tiempo real
"""

import asyncio
import logging
import json
import jwt
from datetime import datetime, timedelta
from typing import Set, Optional
from functools import wraps
from flask import Flask, jsonify, request
from flask_cors import CORS
from flask_socketio import SocketIO, emit
import threading
import time

from database import Database

# Configuración de logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/api_server.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Inicializar Flask y SocketIO
app = Flask(__name__)
app.config['SECRET_KEY'] = 'sandra-secret-key-change-in-production'
app.config['JWT_SECRET_KEY'] = 'sandra-jwt-secret-key-change-in-production'
app.config['JWT_ACCESS_TOKEN_EXPIRES'] = timedelta(hours=24)
CORS(app, resources={r"/api/*": {"origins": "*"}})  # Permitir CORS para desarrollo
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

# Inicializar base de datos
db = Database()

# Clientes conectados vía WebSocket
connected_clients: Set[str] = set()


# ==================== Utilidades de Autenticación ====================

def generar_token(usuario_id: str, email: str, rol: str) -> str:
    """
    Generar token JWT para un usuario
    
    Args:
        usuario_id: ID del usuario
        email: Email del usuario
        rol: Rol del usuario
    
    Returns:
        Token JWT
    """
    payload = {
        'usuario_id': usuario_id,
        'email': email,
        'rol': rol,
        'exp': datetime.utcnow() + app.config['JWT_ACCESS_TOKEN_EXPIRES'],
        'iat': datetime.utcnow()
    }
    return jwt.encode(payload, app.config['JWT_SECRET_KEY'], algorithm='HS256')


def verificar_token(token: str) -> Optional[dict]:
    """
    Verificar y decodificar token JWT
    
    Args:
        token: Token JWT
    
    Returns:
        Payload decodificado o None si es inválido
    """
    try:
        payload = jwt.decode(token, app.config['JWT_SECRET_KEY'], algorithms=['HS256'])
        return payload
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None


def requiere_autenticacion(f):
    """
    Decorador para proteger endpoints que requieren autenticación
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        token = None
        
        # Obtener token del header Authorization
        if 'Authorization' in request.headers:
            auth_header = request.headers['Authorization']
            try:
                token = auth_header.split(' ')[1]  # Formato: "Bearer <token>"
            except IndexError:
                return jsonify({
                    'success': False,
                    'error': 'Token inválido'
                }), 401
        
        if not token:
            return jsonify({
                'success': False,
                'error': 'Token de autenticación requerido'
            }), 401
        
        payload = verificar_token(token)
        if not payload:
            return jsonify({
                'success': False,
                'error': 'Token inválido o expirado'
            }), 401
        
        # Agregar información del usuario a la request
        request.current_user = payload
        return f(*args, **kwargs)
    
    return decorated_function


# ==================== Endpoints REST ====================

@app.route('/api/health', methods=['GET'])
def health_check():
    """Endpoint de salud del servidor"""
    return jsonify({
        'status': 'ok',
        'timestamp': datetime.now().isoformat(),
        'service': 'S.A.N.D.R.A. API Server'
    })


@app.route('/api/alertas', methods=['GET'])
def get_alertas():
    """
    Obtener lista de alertas
    
    Query params:
        estado: Filtrar por estado (activa, confirmada, resuelta)
        usuario_id: Filtrar por ID de usuario
        limit: Límite de resultados (default: 100)
        offset: Offset para paginación (default: 0)
    """
    try:
        estado = request.args.get('estado')
        usuario_id = request.args.get('usuario_id')
        limit = int(request.args.get('limit', 100))
        offset = int(request.args.get('offset', 0))
        
        alertas = db.get_alertas(
            estado=estado,
            usuario_id=usuario_id,
            limit=limit,
            offset=offset
        )
        
        return jsonify({
            'success': True,
            'count': len(alertas),
            'alertas': alertas
        })
    
    except Exception as e:
        logger.error(f"Error al obtener alertas: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/alertas/<int:alerta_id>', methods=['GET'])
def get_alerta(alerta_id: int):
    """Obtener detalle de una alerta específica"""
    try:
        alerta = db.get_alerta(alerta_id)
        
        if not alerta:
            return jsonify({
                'success': False,
                'error': 'Alerta no encontrada'
            }), 404
        
        return jsonify({
            'success': True,
            'alerta': alerta
        })
    
    except Exception as e:
        logger.error(f"Error al obtener alerta {alerta_id}: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/alertas/<int:alerta_id>/confirmar', methods=['POST'])
def confirmar_alerta(alerta_id: int):
    """Confirmar una alerta"""
    try:
        success = db.confirmar_alerta(alerta_id)
        
        if not success:
            return jsonify({
                'success': False,
                'error': 'Alerta no encontrada'
            }), 404
        
        # Notificar a clientes WebSocket
        alerta = db.get_alerta(alerta_id)
        socketio.emit('alerta_actualizada', {
            'alerta_id': alerta_id,
            'estado': 'confirmada',
            'alerta': alerta
        }, broadcast=True)
        
        return jsonify({
            'success': True,
            'message': 'Alerta confirmada',
            'alerta_id': alerta_id
        })
    
    except Exception as e:
        logger.error(f"Error al confirmar alerta {alerta_id}: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/alertas/<int:alerta_id>/resolver', methods=['POST'])
def resolver_alerta(alerta_id: int):
    """Resolver una alerta"""
    try:
        data = request.get_json() or {}
        notas = data.get('notas')
        
        success = db.resolver_alerta(alerta_id, notas=notas)
        
        if not success:
            return jsonify({
                'success': False,
                'error': 'Alerta no encontrada'
            }), 404
        
        # Notificar a clientes WebSocket
        alerta = db.get_alerta(alerta_id)
        socketio.emit('alerta_actualizada', {
            'alerta_id': alerta_id,
            'estado': 'resuelta',
            'alerta': alerta
        }, broadcast=True)
        
        return jsonify({
            'success': True,
            'message': 'Alerta resuelta',
            'alerta_id': alerta_id
        })
    
    except Exception as e:
        logger.error(f"Error al resolver alerta {alerta_id}: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/alertas/activas', methods=['GET'])
def get_alertas_activas():
    """Obtener todas las alertas activas"""
    try:
        alertas = db.get_alertas_activas()
        
        return jsonify({
            'success': True,
            'count': len(alertas),
            'alertas': alertas
        })
    
    except Exception as e:
        logger.error(f"Error al obtener alertas activas: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/estadisticas', methods=['GET'])
def get_estadisticas():
    """Obtener estadísticas del sistema"""
    try:
        stats = db.get_estadisticas()
        
        return jsonify({
            'success': True,
            'estadisticas': stats
        })
    
    except Exception as e:
        logger.error(f"Error al obtener estadísticas: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/usuarios/<usuario_id>', methods=['GET'])
@requiere_autenticacion
def get_usuario(usuario_id: str):
    """Obtener información de un usuario"""
    try:
        usuario = db.get_usuario(usuario_id)
        
        if not usuario:
            return jsonify({
                'success': False,
                'error': 'Usuario no encontrado'
            }), 404
        
        return jsonify({
            'success': True,
            'usuario': usuario
        })
    
    except Exception as e:
        logger.error(f"Error al obtener usuario {usuario_id}: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/usuarios', methods=['GET'])
@requiere_autenticacion
def listar_usuarios():
    """Obtener listado de usuarios registrados en el sistema"""
    try:
        activo_param = request.args.get('activo')
        grupo_vulnerable = request.args.get('grupo_vulnerable')
        limit = max(1, min(int(request.args.get('limit', 100)), 500))
        offset = max(0, int(request.args.get('offset', 0)))

        activo = None
        if activo_param is not None:
            activo = activo_param.lower() in ('1', 'true', 'si', 'sí', 'yes')

        usuarios = db.get_usuarios(
            activo=activo,
            grupo_vulnerable=grupo_vulnerable,
            limit=limit,
            offset=offset
        )

        return jsonify({
            'success': True,
            'count': len(usuarios),
            'usuarios': usuarios
        })

    except Exception as e:
        logger.error(f"Error al listar usuarios: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


# ==================== Endpoints de Autenticación ====================

@app.route('/api/auth/registro', methods=['POST'])
def registro():
    """Registrar nuevo usuario del sistema"""
    try:
        data = request.get_json()
        
        # Validar campos requeridos
        campos_requeridos = ['nombre', 'apellido', 'email', 'password']
        for campo in campos_requeridos:
            if not data.get(campo):
                return jsonify({
                    'success': False,
                    'error': f'Campo requerido: {campo}'
                }), 400
        
        # Crear usuario
        usuario_data = {
            'nombre': data.get('nombre'),
            'apellido': data.get('apellido'),
            'email': data.get('email'),
            'password': data.get('password'),
            'rol': data.get('rol', 'operador')
        }
        
        usuario_id = db.crear_usuario_sistema(usuario_data)
        
        if not usuario_id:
            return jsonify({
                'success': False,
                'error': 'Error al crear usuario. El email puede estar en uso.'
            }), 400
        
        # Generar token
        token = generar_token(usuario_id, usuario_data['email'], usuario_data['rol'])
        
        # Obtener datos del usuario (sin password)
        usuario = db.get_usuario_sistema(usuario_id)
        
        return jsonify({
            'success': True,
            'token': token,
            'usuario': usuario
        }), 201
    
    except Exception as e:
        logger.error(f"Error en registro: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/auth/login', methods=['POST'])
def login():
    """Iniciar sesión"""
    try:
        data = request.get_json()
        
        if not data.get('email') or not data.get('password'):
            return jsonify({
                'success': False,
                'error': 'Email y contraseña son requeridos'
            }), 400
        
        # Autenticar usuario
        usuario = db.autenticar_usuario_sistema(data.get('email'), data.get('password'))
        
        if not usuario:
            return jsonify({
                'success': False,
                'error': 'Credenciales inválidas'
            }), 401
        
        # Generar token
        token = generar_token(usuario['usuario_id'], usuario['email'], usuario['rol'])
        
        return jsonify({
            'success': True,
            'token': token,
            'usuario': usuario
        })
    
    except Exception as e:
        logger.error(f"Error en login: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/auth/verificar', methods=['GET'])
@requiere_autenticacion
def verificar():
    """Verificar token y obtener información del usuario"""
    try:
        usuario_id = request.current_user.get('usuario_id')
        usuario = db.get_usuario_sistema(usuario_id)
        
        if not usuario:
            return jsonify({
                'success': False,
                'error': 'Usuario no encontrado'
            }), 404
        
        return jsonify({
            'success': True,
            'usuario': usuario
        })
    
    except Exception as e:
        logger.error(f"Error al verificar token: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


# ==================== WebSocket Events ====================

@socketio.on('connect')
def handle_connect():
    """Manejar conexión de cliente WebSocket"""
    client_id = request.sid
    connected_clients.add(client_id)
    logger.info(f"Cliente WebSocket conectado: {client_id} (Total: {len(connected_clients)})")
    
    # Enviar estado inicial
    emit('connected', {
        'message': 'Conectado al servidor S.A.N.D.R.A.',
        'timestamp': datetime.now().isoformat()
    })


@socketio.on('disconnect')
def handle_disconnect():
    """Manejar desconexión de cliente WebSocket"""
    client_id = request.sid
    connected_clients.discard(client_id)
    logger.info(f"Cliente WebSocket desconectado: {client_id} (Total: {len(connected_clients)})")


@socketio.on('subscribe_alertas')
def handle_subscribe():
    """Cliente se suscribe a actualizaciones de alertas"""
    client_id = request.sid
    logger.info(f"Cliente {client_id} suscrito a alertas")
    
    # Enviar alertas activas actuales
    alertas_activas = db.get_alertas_activas()
    emit('alertas_activas', {
        'alertas': alertas_activas,
        'count': len(alertas_activas)
    })


# ==================== Funciones de Utilidad ====================

def notificar_nueva_alerta(alerta_data: dict):
    """
    Notificar a todos los clientes WebSocket sobre una nueva alerta
    
    Args:
        alerta_data: Datos de la alerta
    """
    try:
        socketio.emit('nueva_alerta', {
            'alerta': alerta_data,
            'timestamp': datetime.now().isoformat()
        }, broadcast=True)
        
        logger.info(f"Nueva alerta notificada vía WebSocket: {alerta_data.get('usuario_id')}")
    
    except Exception as e:
        logger.error(f"Error al notificar nueva alerta: {e}")


def broadcast_estadisticas():
    """Emitir estadísticas actualizadas a todos los clientes"""
    try:
        stats = db.get_estadisticas()
        socketio.emit('estadisticas_actualizadas', {
            'estadisticas': stats,
            'timestamp': datetime.now().isoformat()
        }, broadcast=True)
    
    except Exception as e:
        logger.error(f"Error al broadcast estadísticas: {e}")


# ==================== Función Principal ====================

def run_server(host: str = '0.0.0.0', port: int = 5000, debug: bool = False):
    """
    Ejecutar el servidor API
    
    Args:
        host: Host donde escuchar
        port: Puerto donde escuchar
        debug: Modo debug
    """
    logger.info(f"Iniciando servidor API en http://{host}:{port}")
    
    try:
        socketio.run(
            app,
            host=host,
            port=port,
            debug=debug,
            allow_unsafe_werkzeug=True
        )
    except Exception as e:
        logger.error(f"Error al iniciar servidor: {e}")
        raise


def main():
    """Función principal"""
    import argparse
    
    parser = argparse.ArgumentParser(description='Servidor API para S.A.N.D.R.A.')
    parser.add_argument('--host', type=str, default='0.0.0.0', help='Host donde escuchar')
    parser.add_argument('--port', type=int, default=5000, help='Puerto donde escuchar')
    parser.add_argument('--debug', action='store_true', help='Modo debug')
    
    args = parser.parse_args()
    
    run_server(host=args.host, port=args.port, debug=args.debug)


if __name__ == "__main__":
    main()


