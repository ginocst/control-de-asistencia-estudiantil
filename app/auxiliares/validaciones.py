"""Validación de entradas. Basado en app/auxiliares/validaciones.py de la unidad 3."""
import re
from datetime import datetime
from decimal import Decimal, InvalidOperation

from ..modelos.enums import EstadoAsistencia, Modalidad, RolUsuario


def validar_rut(rut):
    patron_rut = r'^\d{1,3}(\.?\d{3})*-[0-9kK]$'
    
    if re.match(patron_rut, rut):
        rut_limpio = rut.replace('.', '').replace('-', '')
        dig_ver = rut_limpio[-1]
        num_rut = rut_limpio[:-1]
        rut_invertido = num_rut[::-1]
        
        multiplicador = 2
        suma = 0
        
        for num in rut_invertido:
            suma += int(num) * multiplicador
            multiplicador += 1
            if multiplicador > 7:
                multiplicador = 2
                
        resto = suma % 11
        final = 11 - resto
        
        digito_calculado = ''
        if final == 11:
            digito_calculado = '0'
        elif final == 10:
            digito_calculado = 'k'
        else:
            digito_calculado = str(final)
            
        if digito_calculado.upper() == dig_ver.upper():
            mensaje = 'RUT válido'
        else:
            mensaje = 'RUT inválido'
            rut = ''
    else:
        mensaje = 'Formato de RUT incorrecto'
        rut = ''
    
    return rut, mensaje


def validar_correo(correo):
    patron_correo = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    
    if not re.match(patron_correo, correo):
        mensaje = 'Formato de correo incorrecto'
        correo = ''
    else:
        mensaje = 'Formato de correo correcto'
    
    return correo, mensaje


MODALIDADES = tuple(Modalidad.valores())
ESTADOS_ASISTENCIA = tuple(EstadoAsistencia.valores())
ROLES = tuple(RolUsuario.valores())


def _validar_opcion(valor, opciones, nombre_campo):
    valor = valor.strip().lower()
    if valor not in opciones:
        return '', f"{nombre_campo} inválido, debe ser: {', '.join(opciones)}."
    return valor, f"{nombre_campo} válido."


def validar_modalidad(modalidad):
    return _validar_opcion(modalidad, MODALIDADES, "Modalidad")


def validar_estado_asistencia(estado):
    return _validar_opcion(estado, ESTADOS_ASISTENCIA, "Estado de asistencia")


def validar_rol(rol):
    return _validar_opcion(rol, ROLES, "Rol")


def validar_motivo(motivo):
    motivo = motivo.strip()
    if not motivo:
        return '', "El motivo es obligatorio."
    return motivo, "Motivo válido."


def validar_porcentaje(valor):
    try:
        porcentaje = Decimal(valor.strip())
    except InvalidOperation:
        return None, "El porcentaje debe ser numérico."

    if not porcentaje.is_finite() or not 0 <= porcentaje <= 100:
        return None, "El porcentaje debe estar entre 0 y 100."
    return porcentaje, "Porcentaje válido."


def calcular_porcentaje_asistencia(presentes, total):
    if total <= 0:
        return Decimal("0.00")
    return (Decimal(presentes) * 100 / Decimal(total)).quantize(Decimal("0.01"))


def esta_en_riesgo(porcentaje, minimo):
    return Decimal(porcentaje) < Decimal(minimo)


def validar_texto(valor, campo, maximo, minimo=1):
    valor = (valor or "").strip()
    if len(valor) < minimo:
        return "", f"{campo}: es obligatorio (mínimo {minimo} caracteres)."
    if len(valor) > maximo:
        return "", f"{campo}: no puede exceder {maximo} caracteres."
    return valor, f"{campo} válido."


def validar_fecha(valor, formato="%Y-%m-%d"):
    try:
        return datetime.strptime((valor or "").strip(), formato), "Fecha válida."
    except ValueError:
        return None, "Fecha con formato inválido."


def validar_clave(clave):
    if len(clave) < 10 or len(clave) > 128:
        return "", "La contraseña debe tener entre 10 y 128 caracteres."
    if not (re.search("[a-z]", clave) and re.search("[A-Z]", clave) and re.search(r"\d", clave)):
        return "", "La contraseña debe combinar mayúsculas, minúsculas y números."
    return clave, "Contraseña válida."
