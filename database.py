#!/usr/bin/env python3
"""
Database - Gestión de base de datos SQLite para alertas
Sistema S.A.N.D.R.A.
"""

import sqlite3
import logging
import os
import hashlib
import secrets
from typing import Optional, List, Dict, Any
from datetime import datetime, timedelta
from contextlib import contextmanager

logger = logging.getLogger(__name__)


class Database:
    """Gestor de base de datos SQLite para alertas"""
    
    def __init__(self, db_path: str = "data/sandra.db"):
        """
        Inicializar conexión a base de datos
        
        Args:
            db_path: Ruta al archivo de base de datos
        """
        # Crear directorio si no existe
        db_dir = os.path.dirname(db_path)
        if db_dir and not os.path.exists(db_dir):
            os.makedirs(db_dir, exist_ok=True)
        
        self.db_path = db_path
        self._init_database()
    
    @contextmanager
    def _get_connection(self):
        """Context manager para conexiones a la base de datos"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row  # Permite acceso por nombre de columna
        try:
            yield conn
            conn.commit()
        except Exception as e:
            conn.rollback()
            logger.error(f"Error en transacción de BD: {e}")
            raise
        finally:
            conn.close()
    
    def _init_database(self):
        """Inicializar esquema de base de datos"""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            # Tabla de alertas
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS alertas (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    usuario_id TEXT NOT NULL,
                    latitud REAL,
                    longitud REAL,
                    tipo_alerta TEXT NOT NULL,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                    estado TEXT DEFAULT 'activa',
                    telefono_origen TEXT,
                    mensaje_raw TEXT,
                    confirmado_at DATETIME,
                    resuelto_at DATETIME,
                    notas TEXT
                )
            """)
            
            # Índices para mejorar rendimiento
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_usuario_id ON alertas(usuario_id)
            """)
            
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_timestamp ON alertas(timestamp)
            """)
            
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_estado ON alertas(estado)
            """)
            
            # Tabla de usuarios - Estructura completa
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS usuarios (
                    usuario_id TEXT PRIMARY KEY,
                    nombre TEXT NOT NULL,
                    apellido TEXT,
                    telefono TEXT,
                    email TEXT,
                    fecha_nacimiento DATE,
                    direccion TEXT,
                    ciudad TEXT,
                    provincia TEXT,
                    codigo_postal TEXT,
                    grupo_vulnerable TEXT,
                    contacto_emergencia_nombre TEXT,
                    contacto_emergencia_telefono TEXT,
                    contacto_emergencia_relacion TEXT,
                    activo INTEGER DEFAULT 1,
                    fecha_registro DATETIME DEFAULT CURRENT_TIMESTAMP,
                    fecha_ultima_alerta DATETIME,
                    total_alertas INTEGER DEFAULT 0,
                    notas TEXT,
                    creado_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    actualizado_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Índices para usuarios
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_usuarios_activo ON usuarios(activo)
            """)
            
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_usuarios_telefono ON usuarios(telefono)
            """)
            
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_usuarios_grupo ON usuarios(grupo_vulnerable)
            """)
            
            # Tabla de usuarios del sistema (administradores/operadores)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS usuarios_sistema (
                    usuario_id TEXT PRIMARY KEY,
                    nombre TEXT NOT NULL,
                    apellido TEXT,
                    email TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    rol TEXT DEFAULT 'operador',
                    activo INTEGER DEFAULT 1,
                    ultimo_acceso DATETIME,
                    creado_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    actualizado_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Índices para usuarios del sistema
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_usuarios_sistema_email ON usuarios_sistema(email)
            """)
            
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_usuarios_sistema_activo ON usuarios_sistema(activo)
            """)
            
            # Tabla de configuración del sistema
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS configuracion (
                    clave TEXT PRIMARY KEY,
                    valor TEXT,
                    descripcion TEXT,
                    actualizado_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            conn.commit()
            logger.info("Base de datos inicializada correctamente")
    
    def insert_alerta(self, alerta_data: Dict[str, Any]) -> Optional[int]:
        """
        Insertar una nueva alerta en la base de datos
        
        Args:
            alerta_data: Diccionario con datos de la alerta
        
        Returns:
            ID de la alerta insertada o None si hay error
        """
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                
                cursor.execute("""
                    INSERT INTO alertas (
                        usuario_id, latitud, longitud, tipo_alerta,
                        estado, telefono_origen, mensaje_raw, timestamp
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    alerta_data.get('usuario_id'),
                    alerta_data.get('latitud'),
                    alerta_data.get('longitud'),
                    alerta_data.get('tipo_alerta', 'SOS'),
                    alerta_data.get('estado', 'activa'),
                    alerta_data.get('telefono_origen'),
                    alerta_data.get('mensaje_raw') or alerta_data.get('mensaje_original'),
                    alerta_data.get('timestamp') or datetime.now().isoformat()
                ))
                
                alerta_id = cursor.lastrowid
                logger.info(f"Alerta insertada con ID: {alerta_id}")
                return alerta_id
                
        except Exception as e:
            logger.error(f"Error al insertar alerta: {e}")
            return None
    
    def get_alerta(self, alerta_id: int) -> Optional[Dict[str, Any]]:
        """
        Obtener una alerta por ID
        
        Args:
            alerta_id: ID de la alerta
        
        Returns:
            Diccionario con datos de la alerta o None
        """
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT * FROM alertas WHERE id = ?", (alerta_id,))
                row = cursor.fetchone()
                
                if row:
                    return dict(row)
                return None
                
        except Exception as e:
            logger.error(f"Error al obtener alerta {alerta_id}: {e}")
            return None
    
    def get_alertas(self, 
                    estado: Optional[str] = None,
                    usuario_id: Optional[str] = None,
                    limit: int = 100,
                    offset: int = 0) -> List[Dict[str, Any]]:
        """
        Obtener lista de alertas con filtros opcionales
        
        Args:
            estado: Filtrar por estado (activa, confirmada, resuelta)
            usuario_id: Filtrar por ID de usuario
            limit: Límite de resultados
            offset: Offset para paginación
        
        Returns:
            Lista de diccionarios con alertas
        """
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                
                query = "SELECT * FROM alertas WHERE 1=1"
                params = []
                
                if estado:
                    query += " AND estado = ?"
                    params.append(estado)
                
                if usuario_id:
                    query += " AND usuario_id = ?"
                    params.append(usuario_id)
                
                query += " ORDER BY timestamp DESC LIMIT ? OFFSET ?"
                params.extend([limit, offset])
                
                cursor.execute(query, params)
                rows = cursor.fetchall()
                
                return [dict(row) for row in rows]
                
        except Exception as e:
            logger.error(f"Error al obtener alertas: {e}")
            return []
    
    def get_alertas_activas(self) -> List[Dict[str, Any]]:
        """
        Obtener todas las alertas activas
        
        Returns:
            Lista de alertas activas
        """
        return self.get_alertas(estado='activa')
    
    def update_alerta_estado(self, alerta_id: int, nuevo_estado: str, notas: Optional[str] = None) -> bool:
        """
        Actualizar el estado de una alerta
        
        Args:
            alerta_id: ID de la alerta
            nuevo_estado: Nuevo estado (activa, confirmada, resuelta)
            notas: Notas adicionales (opcional)
        
        Returns:
            True si se actualizó correctamente
        """
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                
                # Actualizar campos según el estado
                update_fields = ["estado = ?"]
                params = [nuevo_estado]
                
                if nuevo_estado == 'confirmada':
                    update_fields.append("confirmado_at = ?")
                    params.append(datetime.now().isoformat())
                elif nuevo_estado == 'resuelta':
                    update_fields.append("resuelto_at = ?")
                    params.append(datetime.now().isoformat())
                
                if notas:
                    update_fields.append("notas = ?")
                    params.append(notas)
                
                params.append(alerta_id)
                
                query = f"UPDATE alertas SET {', '.join(update_fields)} WHERE id = ?"
                cursor.execute(query, params)
                
                if cursor.rowcount > 0:
                    logger.info(f"Alerta {alerta_id} actualizada a estado: {nuevo_estado}")
                    return True
                else:
                    logger.warning(f"No se encontró alerta con ID: {alerta_id}")
                    return False
                
        except Exception as e:
            logger.error(f"Error al actualizar estado de alerta: {e}")
            return False
    
    def confirmar_alerta(self, alerta_id: int) -> bool:
        """
        Confirmar una alerta
        
        Args:
            alerta_id: ID de la alerta
        
        Returns:
            True si se confirmó correctamente
        """
        return self.update_alerta_estado(alerta_id, 'confirmada')
    
    def resolver_alerta(self, alerta_id: int, notas: Optional[str] = None) -> bool:
        """
        Marcar una alerta como resuelta
        
        Args:
            alerta_id: ID de la alerta
            notas: Notas sobre la resolución
        
        Returns:
            True si se resolvió correctamente
        """
        return self.update_alerta_estado(alerta_id, 'resuelta', notas)
    
    def get_estadisticas(self) -> Dict[str, Any]:
        """
        Obtener estadísticas de alertas
        
        Returns:
            Diccionario con estadísticas
        """
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                
                stats = {}
                
                # Total de alertas
                cursor.execute("SELECT COUNT(*) FROM alertas")
                stats['total'] = cursor.fetchone()[0]
                
                # Por estado
                cursor.execute("""
                    SELECT estado, COUNT(*) 
                    FROM alertas 
                    GROUP BY estado
                """)
                stats['por_estado'] = {row[0]: row[1] for row in cursor.fetchall()}
                
                # Alertas de hoy
                cursor.execute("""
                    SELECT COUNT(*) 
                    FROM alertas 
                    WHERE DATE(timestamp) = DATE('now')
                """)
                stats['hoy'] = cursor.fetchone()[0]
                
                # Alertas de esta semana
                cursor.execute("""
                    SELECT COUNT(*) 
                    FROM alertas 
                    WHERE timestamp >= datetime('now', '-7 days')
                """)
                stats['esta_semana'] = cursor.fetchone()[0]
                
                return stats
                
        except Exception as e:
            logger.error(f"Error al obtener estadísticas: {e}")
            return {}
    
    def limpiar_alertas_antiguas(self, dias: int = 90) -> int:
        """
        Eliminar alertas más antiguas que el número de días especificado
        
        Args:
            dias: Número de días a mantener
        
        Returns:
            Número de alertas eliminadas
        """
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                
                fecha_limite = (datetime.now() - timedelta(days=dias)).isoformat()
                
                cursor.execute("""
                    DELETE FROM alertas 
                    WHERE timestamp < ?
                """, (fecha_limite,))
                
                eliminadas = cursor.rowcount
                logger.info(f"Eliminadas {eliminadas} alertas anteriores a {dias} días")
                return eliminadas
                
        except Exception as e:
            logger.error(f"Error al limpiar alertas antiguas: {e}")
            return 0
    
    def insert_usuario(self, usuario_data: Dict[str, Any]) -> bool:
        """
        Insertar o actualizar información de usuario
        
        Args:
            usuario_data: Diccionario con datos del usuario
        
        Returns:
            True si se guardó correctamente
        """
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                
                # Verificar si el usuario existe
                existe = self.get_usuario(usuario_data.get('usuario_id'))
                
                if existe:
                    # Actualizar usuario existente
                    cursor.execute("""
                        UPDATE usuarios SET
                            nombre = ?,
                            apellido = ?,
                            telefono = ?,
                            email = ?,
                            fecha_nacimiento = ?,
                            direccion = ?,
                            ciudad = ?,
                            provincia = ?,
                            codigo_postal = ?,
                            grupo_vulnerable = ?,
                            contacto_emergencia_nombre = ?,
                            contacto_emergencia_telefono = ?,
                            contacto_emergencia_relacion = ?,
                            activo = ?,
                            notas = ?,
                            actualizado_at = ?
                        WHERE usuario_id = ?
                    """, (
                        usuario_data.get('nombre'),
                        usuario_data.get('apellido'),
                        usuario_data.get('telefono'),
                        usuario_data.get('email'),
                        usuario_data.get('fecha_nacimiento'),
                        usuario_data.get('direccion'),
                        usuario_data.get('ciudad'),
                        usuario_data.get('provincia'),
                        usuario_data.get('codigo_postal'),
                        usuario_data.get('grupo_vulnerable'),
                        usuario_data.get('contacto_emergencia_nombre'),
                        usuario_data.get('contacto_emergencia_telefono'),
                        usuario_data.get('contacto_emergencia_relacion'),
                        usuario_data.get('activo', 1),
                        usuario_data.get('notas'),
                        datetime.now().isoformat(),
                        usuario_data.get('usuario_id')
                    ))
                else:
                    # Insertar nuevo usuario
                    cursor.execute("""
                        INSERT INTO usuarios (
                            usuario_id, nombre, apellido, telefono, email,
                            fecha_nacimiento, direccion, ciudad, provincia,
                            codigo_postal, grupo_vulnerable,
                            contacto_emergencia_nombre, contacto_emergencia_telefono,
                            contacto_emergencia_relacion, activo, notas,
                            fecha_registro, creado_at, actualizado_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        usuario_data.get('usuario_id'),
                        usuario_data.get('nombre'),
                        usuario_data.get('apellido'),
                        usuario_data.get('telefono'),
                        usuario_data.get('email'),
                        usuario_data.get('fecha_nacimiento'),
                        usuario_data.get('direccion'),
                        usuario_data.get('ciudad'),
                        usuario_data.get('provincia'),
                        usuario_data.get('codigo_postal'),
                        usuario_data.get('grupo_vulnerable'),
                        usuario_data.get('contacto_emergencia_nombre'),
                        usuario_data.get('contacto_emergencia_telefono'),
                        usuario_data.get('contacto_emergencia_relacion'),
                        usuario_data.get('activo', 1),
                        usuario_data.get('notas'),
                        datetime.now().isoformat(),
                        datetime.now().isoformat(),
                        datetime.now().isoformat()
                    ))
                
                logger.info(f"Usuario {usuario_data.get('usuario_id')} guardado/actualizado")
                return True
                
        except Exception as e:
            logger.error(f"Error al guardar usuario: {e}")
            return False
    
    def get_usuario(self, usuario_id: str) -> Optional[Dict[str, Any]]:
        """
        Obtener información de un usuario
        
        Args:
            usuario_id: ID del usuario
        
        Returns:
            Diccionario con datos del usuario o None
        """
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT * FROM usuarios WHERE usuario_id = ?", (usuario_id,))
                row = cursor.fetchone()
                
                if row:
                    usuario = dict(row)
                    # Convertir activo de INTEGER a boolean
                    usuario['activo'] = bool(usuario.get('activo', 0))
                    return usuario
                return None
                
        except Exception as e:
            logger.error(f"Error al obtener usuario: {e}")
            return None
    
    def get_usuarios(self, 
                     activo: Optional[bool] = None,
                     grupo_vulnerable: Optional[str] = None,
                     limit: int = 100,
                     offset: int = 0) -> List[Dict[str, Any]]:
        """
        Obtener lista de usuarios con filtros opcionales
        
        Args:
            activo: Filtrar por estado activo (True/False)
            grupo_vulnerable: Filtrar por grupo vulnerable
            limit: Límite de resultados
            offset: Offset para paginación
        
        Returns:
            Lista de diccionarios con usuarios
        """
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                
                query = "SELECT * FROM usuarios WHERE 1=1"
                params = []
                
                if activo is not None:
                    query += " AND activo = ?"
                    params.append(1 if activo else 0)
                
                if grupo_vulnerable:
                    query += " AND grupo_vulnerable = ?"
                    params.append(grupo_vulnerable)
                
                query += " ORDER BY nombre, apellido LIMIT ? OFFSET ?"
                params.extend([limit, offset])
                
                cursor.execute(query, params)
                rows = cursor.fetchall()
                
                usuarios = []
                for row in rows:
                    usuario = dict(row)
                    usuario['activo'] = bool(usuario.get('activo', 0))
                    usuarios.append(usuario)
                
                return usuarios
                
        except Exception as e:
            logger.error(f"Error al obtener usuarios: {e}")
            return []
    
    def delete_usuario(self, usuario_id: str) -> bool:
        """
        Eliminar un usuario (marcar como inactivo en lugar de borrar)
        
        Args:
            usuario_id: ID del usuario
        
        Returns:
            True si se eliminó correctamente
        """
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                
                cursor.execute("""
                    UPDATE usuarios 
                    SET activo = 0, actualizado_at = ?
                    WHERE usuario_id = ?
                """, (datetime.now().isoformat(), usuario_id))
                
                if cursor.rowcount > 0:
                    logger.info(f"Usuario {usuario_id} marcado como inactivo")
                    return True
                else:
                    logger.warning(f"No se encontró usuario con ID: {usuario_id}")
                    return False
                
        except Exception as e:
            logger.error(f"Error al eliminar usuario: {e}")
            return False
    
    def actualizar_estadisticas_usuario(self, usuario_id: str) -> bool:
        """
        Actualizar estadísticas de un usuario (total de alertas, última alerta)
        
        Args:
            usuario_id: ID del usuario
        
        Returns:
            True si se actualizó correctamente
        """
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                
                # Obtener total de alertas y última alerta
                cursor.execute("""
                    SELECT COUNT(*) as total, MAX(timestamp) as ultima_alerta
                    FROM alertas
                    WHERE usuario_id = ?
                """, (usuario_id,))
                
                result = cursor.fetchone()
                total_alertas = result[0] if result else 0
                ultima_alerta = result[1] if result and result[1] else None
                
                # Actualizar usuario
                cursor.execute("""
                    UPDATE usuarios 
                    SET total_alertas = ?,
                        fecha_ultima_alerta = ?,
                        actualizado_at = ?
                    WHERE usuario_id = ?
                """, (total_alertas, ultima_alerta, datetime.now().isoformat(), usuario_id))
                
                logger.info(f"Estadísticas actualizadas para usuario {usuario_id}")
                return True
                
        except Exception as e:
            logger.error(f"Error al actualizar estadísticas de usuario: {e}")
            return False
    
    def generar_id_usuario(self) -> str:
        """
        Generar ID único para usuario del sistema con formato SD-XXXXXX
        
        Returns:
            ID único en formato SD-XXXXXX
        """
        while True:
            # Generar número aleatorio de 6 dígitos
            numero = secrets.randbelow(1000000)
            usuario_id = f"SD-{numero:06d}"
            
            # Verificar que no exista
            if not self.get_usuario_sistema(usuario_id):
                return usuario_id
    
    def hash_password(self, password: str) -> str:
        """
        Hashear contraseña usando SHA-256 con salt
        
        Args:
            password: Contraseña en texto plano
        
        Returns:
            Hash de la contraseña
        """
        salt = secrets.token_hex(16)
        password_hash = hashlib.sha256((password + salt).encode()).hexdigest()
        return f"{salt}:{password_hash}"
    
    def verify_password(self, password: str, password_hash: str) -> bool:
        """
        Verificar contraseña contra hash
        
        Args:
            password: Contraseña en texto plano
            password_hash: Hash almacenado (formato: salt:hash)
        
        Returns:
            True si la contraseña es correcta
        """
        try:
            salt, stored_hash = password_hash.split(':')
            computed_hash = hashlib.sha256((password + salt).encode()).hexdigest()
            return computed_hash == stored_hash
        except Exception:
            return False
    
    def crear_usuario_sistema(self, usuario_data: Dict[str, Any]) -> Optional[str]:
        """
        Crear nuevo usuario del sistema (administrador/operador)
        
        Args:
            usuario_data: Diccionario con datos del usuario (nombre, apellido, email, password, rol)
        
        Returns:
            ID del usuario creado o None si hay error
        """
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                
                # Verificar que el email no exista
                cursor.execute("SELECT usuario_id FROM usuarios_sistema WHERE email = ?", 
                             (usuario_data.get('email'),))
                if cursor.fetchone():
                    logger.warning(f"Email {usuario_data.get('email')} ya existe")
                    return None
                
                # Generar ID único
                usuario_id = self.generar_id_usuario()
                
                # Hashear contraseña
                password_hash = self.hash_password(usuario_data.get('password', ''))
                
                # Insertar usuario
                cursor.execute("""
                    INSERT INTO usuarios_sistema (
                        usuario_id, nombre, apellido, email, password_hash,
                        rol, activo, creado_at, actualizado_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    usuario_id,
                    usuario_data.get('nombre'),
                    usuario_data.get('apellido'),
                    usuario_data.get('email'),
                    password_hash,
                    usuario_data.get('rol', 'operador'),
                    usuario_data.get('activo', 1),
                    datetime.now().isoformat(),
                    datetime.now().isoformat()
                ))
                
                logger.info(f"Usuario del sistema {usuario_id} creado")
                return usuario_id
                
        except Exception as e:
            logger.error(f"Error al crear usuario del sistema: {e}")
            return None
    
    def autenticar_usuario_sistema(self, email: str, password: str) -> Optional[Dict[str, Any]]:
        """
        Autenticar usuario del sistema
        
        Args:
            email: Email del usuario
            password: Contraseña en texto plano
        
        Returns:
            Diccionario con datos del usuario o None si falla la autenticación
        """
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT * FROM usuarios_sistema 
                    WHERE email = ? AND activo = 1
                """, (email,))
                row = cursor.fetchone()
                
                if not row:
                    return None
                
                usuario = dict(row)
                
                # Verificar contraseña
                if not self.verify_password(password, usuario['password_hash']):
                    return None
                
                # Actualizar último acceso
                cursor.execute("""
                    UPDATE usuarios_sistema 
                    SET ultimo_acceso = ?, actualizado_at = ?
                    WHERE usuario_id = ?
                """, (datetime.now().isoformat(), datetime.now().isoformat(), usuario['usuario_id']))
                
                # Eliminar password_hash del resultado
                del usuario['password_hash']
                usuario['activo'] = bool(usuario.get('activo', 0))
                
                return usuario
                
        except Exception as e:
            logger.error(f"Error al autenticar usuario: {e}")
            return None
    
    def get_usuario_sistema(self, usuario_id: str) -> Optional[Dict[str, Any]]:
        """
        Obtener información de un usuario del sistema
        
        Args:
            usuario_id: ID del usuario
        
        Returns:
            Diccionario con datos del usuario o None
        """
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT usuario_id, nombre, apellido, email, rol, activo,
                           ultimo_acceso, creado_at, actualizado_at
                    FROM usuarios_sistema 
                    WHERE usuario_id = ?
                """, (usuario_id,))
                row = cursor.fetchone()
                
                if row:
                    usuario = dict(row)
                    usuario['activo'] = bool(usuario.get('activo', 0))
                    return usuario
                return None
                
        except Exception as e:
            logger.error(f"Error al obtener usuario del sistema: {e}")
            return None


def main():
    """Función de prueba de la base de datos"""
    import json
    
    # Configurar logging
    logging.basicConfig(level=logging.INFO)
    
    db = Database(db_path="data/test_sandra.db")
    
    # Prueba de inserción
    print("=== Prueba de Base de Datos ===\n")
    
    alerta_test = {
        'usuario_id': 'SAND-001',
        'latitud': -25.7423,
        'longitud': -59.1102,
        'tipo_alerta': 'SOS',
        'telefono_origen': '+543701234567',
        'mensaje_raw': 'SAND-001|LAT:-25.7423|LON:-59.1102|SOS'
    }
    
    alerta_id = db.insert_alerta(alerta_test)
    print(f"Alerta insertada con ID: {alerta_id}\n")
    
    # Obtener alerta
    alerta = db.get_alerta(alerta_id)
    print(f"Alerta recuperada: {json.dumps(alerta, indent=2, default=str)}\n")
    
    # Obtener alertas activas
    activas = db.get_alertas_activas()
    print(f"Alertas activas: {len(activas)}\n")
    
    # Confirmar alerta
    db.confirmar_alerta(alerta_id)
    print(f"Alerta {alerta_id} confirmada\n")
    
    # Estadísticas
    stats = db.get_estadisticas()
    print(f"Estadísticas: {json.dumps(stats, indent=2)}\n")


if __name__ == "__main__":
    main()


