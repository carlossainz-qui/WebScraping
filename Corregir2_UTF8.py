"""
Corregir_UTF8.py
----------------
Script para reparar archivos CSV con texto mal codificado (mojibake), por ejemplo:
'AscensiÃƒÂƒÃ‚Â³n' → 'Ascensión'

El problema ocurre cuando un archivo UTF-8 es leído o guardado como Latin-1,
provocando errores en los acentos, eñes y otros caracteres especiales.

Este script detecta y corrige varias capas de corrupción de texto, sin reemplazar
caracteres por signos de interrogación, y genera una copia corregida en formato
UTF-8 con BOM, lista para abrir en Excel o Visual Studio Code.

Autor: Carlos Sainz  
Fecha: 2025-11-04  
"""

import os

# === CONFIGURACIÓN ===
# Ruta completa del archivo CSV a reparar
ruta_archivo = r"C:\Users\Carlos\OneDrive\Desktop\git\mi-primer-repositorio-de-git\WebScraping_Revistas-main\AUTHORS.csv"

# Genera una ruta de salida con el sufijo "_reparado_utf8.csv"
ruta_corregido = os.path.splitext(ruta_archivo)[0] + "_utf8.csv"


def reparar_seguro(texto: str) -> str:
    """
    Intenta reparar texto dañado por errores de codificación UTF-8 → Latin-1.
    
    Realiza hasta tres pasadas, reencodificando el texto solo si detecta patrones
    de corrupción comunes como 'Ã', 'Â', o '�'.

    Parámetros:
        texto (str): contenido del archivo original decodificado como Latin-1.

    Retorna:
        str: texto corregido en codificación UTF-8.
    """
    patrones = ["Ã", "Â", "�"]  # Caracteres que indican codificación rota

    # Realiza hasta tres pasadas para eliminar múltiples capas de mojibake
    for _ in range(3):
        # Solo intenta reparar si detecta alguno de los patrones
        if any(p in texto for p in patrones):
            try:
                # Reencoda el texto (Latin-1 → UTF-8) ignorando errores puntuales
                texto = texto.encode("latin-1", errors="ignore").decode("utf-8", errors="ignore")
            except Exception:
                # Si falla la conversión, detiene el proceso
                break
        else:
            # Si ya no hay patrones, termina antes
            break

    return texto


def main():
    """
    Función principal del script:
    - Lee el archivo en binario (sin modificar los bytes originales).
    - Decodifica el contenido como Latin-1 (para evitar pérdida de datos).
    - Repara texto con múltiples capas de codificación incorrecta.
    - Guarda una copia nueva en UTF-8 con BOM para compatibilidad con Excel.
    """

    print("Iniciando reparación de codificación...")

    # === PASO 1: Leer en binario sin alterar el contenido ===
    with open(ruta_archivo, "rb") as f:
        raw = f.read()

    # === PASO 2: Decodificar como Latin-1 (no destruye datos UTF-8 corruptos) ===
    texto = raw.decode("latin-1")

    # === PASO 3: Aplicar reparación segura ===
    texto_reparado = reparar_seguro(texto)

    # === PASO 4: Guardar el resultado en UTF-8 con BOM ===
    with open(ruta_corregido, "w", encoding="utf-8-sig", newline="") as f:
        f.write(texto_reparado)

    print("Reparación completada con éxito.")
    print(f"Archivo corregido guardado en:\n{ruta_corregido}")


# === PUNTO DE ENTRADA ===
if __name__ == "__main__":
    main()
