#!/usr/bin/env python3
"""
SMS Receiver - Receptor de mensajes SMS desde módulo GSM
Sistema S.A.N.D.R.A.
"""

import serial
import serial.tools.list_ports
import time
import logging
import json
import re
from datetime import datetime
from typing import Optional, Dict, Callable
import sys
import os

# Agregar el directorio backend al path para imports
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from sms_parser import SMSParser
from database import Database

# Configuración de logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/sms_receiver.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class SMSReceiver:
    """Receptor de SMS desde módulo GSM USB"""
    
    def __init__(self, port: Optional[str] = None, baudrate: int = 9600, timeout: int = 1):
        """
        Inicializar receptor de SMS
        
        Args:
            port: Puerto serial (ej: /dev/ttyUSB0). Si None, intenta detectar automáticamente
            baudrate: Velocidad de comunicación (9600 o 115200)
            timeout: Timeout para lectura serial
        """
        self.port = port
        self.baudrate = baudrate
        self.timeout = timeout
        self.serial_connection: Optional[serial.Serial] = None
        self.parser = SMSParser()
        self.database = Database()
        self.running = False
        self.on_sms_received: Optional[Callable] = None
        
    def find_gsm_port(self) -> Optional[str]:
        """
        Buscar automáticamente el puerto del módulo GSM
        
        Returns:
            Ruta del puerto serial o None si no se encuentra
        """
        ports = serial.tools.list_ports.comports()
        
        # Buscar puertos comunes para módulos GSM
        common_ports = ['/dev/ttyUSB', '/dev/ttyACM', '/dev/ttyAMA']
        
        for port in ports:
            port_path = port.device
            logger.info(f"Puerto encontrado: {port_path} - {port.description}")
            
            # Verificar si es un puerto USB o ACM
            if any(port_path.startswith(cp) for cp in common_ports):
                return port_path
        
        return None
    
    def connect(self) -> bool:
        """
        Establecer conexión con el módulo GSM
        
        Returns:
            True si la conexión fue exitosa, False en caso contrario
        """
        try:
            # Si no se especificó puerto, intentar detectarlo
            if not self.port:
                self.port = self.find_gsm_port()
                if not self.port:
                    logger.error("No se pudo encontrar el módulo GSM")
                    return False
                logger.info(f"Puerto detectado automáticamente: {self.port}")
            
            # Abrir conexión serial
            self.serial_connection = serial.Serial(
                port=self.port,
                baudrate=self.baudrate,
                timeout=self.timeout,
                bytesize=serial.EIGHTBITS,
                parity=serial.PARITY_NONE,
                stopbits=serial.STOPBITS_ONE
            )
            
            # Esperar a que el módulo esté listo
            time.sleep(2)
            
            # Verificar conexión con comando AT
            if self.send_at_command("AT", expected_response="OK"):
                logger.info(f"Conexión establecida con módulo GSM en {self.port}")
                return True
            else:
                logger.error("El módulo GSM no responde a comandos AT")
                return False
                
        except serial.SerialException as e:
            logger.error(f"Error al conectar con el módulo GSM: {e}")
            return False
        except Exception as e:
            logger.error(f"Error inesperado al conectar: {e}")
            return False
    
    def send_at_command(self, command: str, timeout: int = 3, expected_response: Optional[str] = None) -> bool:
        """
        Enviar comando AT al módulo GSM
        
        Args:
            command: Comando AT a enviar
            timeout: Tiempo de espera para respuesta
            expected_response: Respuesta esperada (opcional)
        
        Returns:
            True si se recibió la respuesta esperada, False en caso contrario
        """
        if not self.serial_connection or not self.serial_connection.is_open:
            logger.error("Conexión serial no disponible")
            return False
        
        try:
            # Limpiar buffer de entrada
            self.serial_connection.reset_input_buffer()
            
            # Enviar comando
            command_bytes = (command + "\r\n").encode('utf-8')
            self.serial_connection.write(command_bytes)
            logger.debug(f"Comando enviado: {command}")
            
            # Leer respuesta
            time.sleep(0.5)  # Pequeña pausa para que el módulo procese
            response = self._read_response(timeout)
            
            if expected_response:
                return expected_response in response
            return "OK" in response or "ERROR" not in response
            
        except Exception as e:
            logger.error(f"Error al enviar comando AT '{command}': {e}")
            return False
    
    def _read_response(self, timeout: int = 3) -> str:
        """
        Leer respuesta del módulo GSM
        
        Args:
            timeout: Tiempo máximo de espera
        
        Returns:
            Respuesta completa como string
        """
        if not self.serial_connection:
            return ""
        
        response = ""
        start_time = time.time()
        
        while (time.time() - start_time) < timeout:
            if self.serial_connection.in_waiting > 0:
                byte_data = self.serial_connection.read(self.serial_connection.in_waiting)
                response += byte_data.decode('utf-8', errors='ignore')
                time.sleep(0.1)
            else:
                time.sleep(0.1)
        
        return response.strip()
    
    def configure_module(self) -> bool:
        """
        Configurar el módulo GSM para recibir SMS
        
        Returns:
            True si la configuración fue exitosa
        """
        logger.info("Configurando módulo GSM...")
        
        commands = [
            ("AT", "OK"),  # Verificar conexión
            ("AT+CMGF=1", "OK"),  # Modo texto
            ("AT+CNMI=2,2,0,0,0", "OK"),  # Notificación inmediata de SMS
            ("AT+CSQ", None),  # Verificar señal (opcional)
        ]
        
        for cmd, expected in commands:
            if not self.send_at_command(cmd, expected_response=expected):
                logger.warning(f"Comando '{cmd}' no respondió como se esperaba")
                # Continuar de todas formas, algunos comandos pueden fallar sin ser críticos
        
        logger.info("Configuración del módulo completada")
        return True
    
    def read_sms(self, index: int = 1) -> Optional[Dict]:
        """
        Leer un SMS específico por índice
        
        Args:
            index: Índice del SMS a leer
        
        Returns:
            Diccionario con datos del SMS o None si hay error
        """
        command = f'AT+CMGR={index}'
        response = self._read_response_after_command(command)
        
        if not response:
            return None
        
        # Parsear respuesta del formato: +CMGR: "REC READ","+543701234567","","22/01/15,14:32:15+00"\r\nMensaje aquí
        sms_data = self._parse_sms_response(response)
        return sms_data
    
    def _read_response_after_command(self, command: str) -> str:
        """Enviar comando y leer respuesta completa"""
        if not self.serial_connection:
            return ""
        
        self.serial_connection.reset_input_buffer()
        self.serial_connection.write((command + "\r\n").encode('utf-8'))
        time.sleep(1)
        return self._read_response(timeout=5)
    
    def _parse_sms_response(self, response: str) -> Optional[Dict]:
        """
        Parsear respuesta de comando CMGR
        
        Args:
            response: Respuesta completa del módulo
        
        Returns:
            Diccionario con datos del SMS
        """
        # Buscar patrón: +CMGR: "status","number","","date"
        cmgr_match = re.search(r'\+CMGR:\s*"([^"]+)","([^"]+)","([^"]*)","([^"]+)"', response)
        
        if not cmgr_match:
            return None
        
        status = cmgr_match.group(1)
        number = cmgr_match.group(2)
        date_str = cmgr_match.group(4)
        
        # Extraer el mensaje (todo después de la fecha)
        message_match = re.search(r'\+CMGR:.*?\r\n(.*?)(?:\r\nOK|\r\n\+|$)', response, re.DOTALL)
        message = message_match.group(1).strip() if message_match else ""
        
        return {
            'status': status,
            'number': number,
            'date': date_str,
            'message': message
        }
    
    def delete_sms(self, index: int) -> bool:
        """
        Eliminar un SMS por índice
        
        Args:
            index: Índice del SMS a eliminar
        
        Returns:
            True si se eliminó correctamente
        """
        command = f'AT+CMGD={index}'
        return self.send_at_command(command, expected_response="OK")
    
    def process_incoming_sms(self, raw_data: str):
        """
        Procesar SMS entrante en tiempo real
        
        Args:
            raw_data: Datos crudos recibidos del puerto serial
        """
        # Buscar patrón de notificación de SMS: +CMT: "number","","date"\r\nmessage
        cmt_match = re.search(
            r'\+CMT:\s*"([^"]+)","([^"]*)","([^"]+)"\s*\r?\n(.*?)(?:\r\nOK|\r\n\+|$)',
            raw_data,
            re.DOTALL
        )
        
        if not cmt_match:
            return
        
        number = cmt_match.group(1)
        date_str = cmt_match.group(3)
        message = cmt_match.group(4).strip()
        
        logger.info(f"SMS recibido de {number}: {message[:50]}...")
        
        # Parsear el mensaje usando el parser
        parsed_data = self.parser.parse(message)
        
        if parsed_data:
            # Agregar metadatos
            parsed_data['telefono_origen'] = number
            parsed_data['timestamp'] = datetime.now().isoformat()
            parsed_data['mensaje_raw'] = message
            
            # Guardar en base de datos
            alerta_id = self.database.insert_alerta(parsed_data)
            logger.info(f"Alerta guardada en BD con ID: {alerta_id}")
            
            # Notificar callback si está configurado
            if self.on_sms_received:
                try:
                    self.on_sms_received(parsed_data)
                except Exception as e:
                    logger.error(f"Error en callback on_sms_received: {e}")
        else:
            logger.warning(f"No se pudo parsear el SMS: {message}")
    
    def monitor(self):
        """
        Monitorear puerto serial en tiempo real para detectar SMS entrantes
        """
        if not self.serial_connection or not self.serial_connection.is_open:
            logger.error("No hay conexión serial disponible para monitorear")
            return
        
        logger.info("Iniciando monitoreo de SMS...")
        self.running = True
        
        buffer = ""
        
        try:
            while self.running:
                if self.serial_connection.in_waiting > 0:
                    # Leer datos disponibles
                    data = self.serial_connection.read(self.serial_connection.in_waiting)
                    buffer += data.decode('utf-8', errors='ignore')
                    
                    # Procesar si hay una línea completa o notificación de SMS
                    if '\r\n' in buffer or '+CMT:' in buffer:
                        # Buscar notificaciones de SMS
                        if '+CMT:' in buffer:
                            self.process_incoming_sms(buffer)
                            buffer = ""  # Limpiar buffer después de procesar
                        else:
                            # Solo loggear otras respuestas
                            lines = buffer.split('\r\n')
                            buffer = lines[-1]  # Mantener última línea incompleta
                            for line in lines[:-1]:
                                if line.strip() and line.strip() not in ['OK', 'ERROR']:
                                    logger.debug(f"Respuesta del módulo: {line}")
                
                time.sleep(0.1)  # Pequeña pausa para no saturar CPU
                
        except KeyboardInterrupt:
            logger.info("Monitoreo interrumpido por el usuario")
        except Exception as e:
            logger.error(f"Error en monitoreo: {e}")
        finally:
            self.running = False
    
    def stop(self):
        """Detener el monitoreo"""
        self.running = False
        logger.info("Deteniendo receptor de SMS...")
    
    def disconnect(self):
        """Cerrar conexión serial"""
        if self.serial_connection and self.serial_connection.is_open:
            self.serial_connection.close()
            logger.info("Conexión serial cerrada")
    
    def __enter__(self):
        """Context manager entry"""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit"""
        self.stop()
        self.disconnect()


def main():
    """Función principal para ejecutar el receptor de SMS"""
    import argparse
    
    parser = argparse.ArgumentParser(description='Receptor de SMS para S.A.N.D.R.A.')
    parser.add_argument('--port', type=str, help='Puerto serial (ej: /dev/ttyUSB0)')
    parser.add_argument('--baudrate', type=int, default=9600, help='Velocidad de comunicación')
    parser.add_argument('--test', action='store_true', help='Modo de prueba')
    
    args = parser.parse_args()
    
    # Crear receptor
    receiver = SMSReceiver(port=args.port, baudrate=args.baudrate)
    
    try:
        # Conectar
        if not receiver.connect():
            logger.error("No se pudo conectar al módulo GSM")
            return 1
        
        # Configurar módulo
        if not receiver.configure_module():
            logger.error("No se pudo configurar el módulo GSM")
            return 1
        
        # Modo de prueba: leer SMS existentes
        if args.test:
            logger.info("Modo de prueba: leyendo SMS existentes...")
            for i in range(1, 6):  # Intentar leer primeros 5 SMS
                sms = receiver.read_sms(i)
                if sms:
                    logger.info(f"SMS {i}: {sms}")
        else:
            # Modo normal: monitorear en tiempo real
            receiver.monitor()
    
    except KeyboardInterrupt:
        logger.info("Programa interrumpido por el usuario")
    except Exception as e:
        logger.error(f"Error fatal: {e}", exc_info=True)
        return 1
    finally:
        receiver.disconnect()
    
    return 0


if __name__ == "__main__":
    exit(main())


