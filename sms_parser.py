#!/usr/bin/env python3
"""
SMS Parser - Parser de mensajes SMS del sistema S.A.N.D.R.A.
Extrae y valida datos de los mensajes recibidos
"""

import re
import logging
from typing import Optional, Dict
from datetime import datetime

logger = logging.getLogger(__name__)


class SMSParser:
    """Parser para mensajes SMS del formato S.A.N.D.R.A."""
    
    # Patrón del formato esperado: SAND-{ID}|LAT:{lat}|LON:{lon}|{tipo}
    SMS_PATTERN = re.compile(
        r'SAND-(\d+)\|LAT:([-+]?\d+\.?\d*)\|LON:([-+]?\d+\.?\d*)\|(\w+)',
        re.IGNORECASE
    )
    
    # Tipos de alerta válidos
    VALID_ALERT_TYPES = ['SOS', 'EXTRAVIADO', 'CANCELAR', 'TEST', 'AYUDA']
    
    def __init__(self):
        """Inicializar parser"""
        pass
    
    def parse(self, message: str) -> Optional[Dict]:
        """
        Parsear un mensaje SMS y extraer los datos
        
        Args:
            message: Mensaje SMS en formato texto
        
        Returns:
            Diccionario con datos parseados o None si el formato es inválido
        """
        if not message or not isinstance(message, str):
            logger.warning("Mensaje vacío o inválido")
            return None
        
        # Limpiar el mensaje (eliminar espacios y caracteres especiales al inicio/fin)
        message = message.strip()
        
        # Intentar hacer match con el patrón
        match = self.SMS_PATTERN.match(message)
        
        if not match:
            logger.warning(f"Formato de mensaje no reconocido: {message[:50]}")
            return None
        
        try:
            # Extraer grupos del match
            usuario_id = f"SAND-{match.group(1).zfill(3)}"  # Asegurar formato SAND-001
            latitud = float(match.group(2))
            longitud = float(match.group(3))
            tipo_alerta = match.group(4).upper()
            
            # Validar tipo de alerta
            if tipo_alerta not in self.VALID_ALERT_TYPES:
                logger.warning(f"Tipo de alerta no válido: {tipo_alerta}")
                # No retornar None, permitir tipos no reconocidos pero loggear
            
            # Validar coordenadas (rango aproximado para Formosa, Argentina)
            # Latitud: -26 a -25 (aproximado)
            # Longitud: -60 a -59 (aproximado)
            # Permitir un rango más amplio para flexibilidad
            if not (-90 <= latitud <= 90) or not (-180 <= longitud <= 180):
                logger.warning(f"Coordenadas fuera de rango válido: LAT={latitud}, LON={longitud}")
                # No rechazar, pero loggear advertencia
            
            # Construir diccionario de datos
            parsed_data = {
                'usuario_id': usuario_id,
                'latitud': latitud,
                'longitud': longitud,
                'tipo_alerta': tipo_alerta,
                'timestamp': datetime.now().isoformat(),
                'mensaje_original': message
            }
            
            logger.info(f"Mensaje parseado correctamente: {usuario_id} - {tipo_alerta}")
            return parsed_data
            
        except ValueError as e:
            logger.error(f"Error al convertir valores numéricos: {e}")
            return None
        except Exception as e:
            logger.error(f"Error inesperado al parsear mensaje: {e}")
            return None
    
    def validate(self, message: str) -> bool:
        """
        Validar si un mensaje tiene el formato correcto sin parsearlo completamente
        
        Args:
            message: Mensaje a validar
        
        Returns:
            True si el formato es válido, False en caso contrario
        """
        if not message:
            return False
        
        message = message.strip()
        return bool(self.SMS_PATTERN.match(message))
    
    def extract_user_id(self, message: str) -> Optional[str]:
        """
        Extraer solo el ID de usuario del mensaje
        
        Args:
            message: Mensaje SMS
        
        Returns:
            ID de usuario o None
        """
        parsed = self.parse(message)
        return parsed.get('usuario_id') if parsed else None
    
    def get_alert_type(self, message: str) -> Optional[str]:
        """
        Obtener solo el tipo de alerta del mensaje
        
        Args:
            message: Mensaje SMS
        
        Returns:
            Tipo de alerta o None
        """
        parsed = self.parse(message)
        return parsed.get('tipo_alerta') if parsed else None


def main():
    """Función de prueba del parser"""
    parser = SMSParser()
    
    # Mensajes de prueba
    test_messages = [
        "SAND-001|LAT:-25.7423|LON:-59.1102|SOS",
        "SAND-005|LAT:-25.7448|LON:-59.1089|EXTRAVIADO",
        "SAND-123|LAT:-25.7400|LON:-59.1100|CANCELAR",
        "SAND-1|LAT:-25.7423|LON:-59.1102|TEST",
        "Mensaje inválido sin formato",
        "SAND-001|LAT:invalid|LON:-59.1102|SOS",  # Latitud inválida
    ]
    
    print("=== Pruebas del Parser de SMS ===\n")
    
    for i, msg in enumerate(test_messages, 1):
        print(f"Test {i}: {msg}")
        result = parser.parse(msg)
        
        if result:
            print(f"  ✓ Parseado correctamente:")
            print(f"    - Usuario ID: {result['usuario_id']}")
            print(f"    - Latitud: {result['latitud']}")
            print(f"    - Longitud: {result['longitud']}")
            print(f"    - Tipo: {result['tipo_alerta']}")
        else:
            print(f"  ✗ No se pudo parsear")
        print()


if __name__ == "__main__":
    main()


