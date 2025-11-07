"""
WebScrapin_PDFs_Auto.py
----------------------------------------
Script para automatizar la extracción de enlaces a archivos PDF desde URLs de artículos
científicos o revistas académicas, y así conseguir la lista de autores potenciales e 
incluirlos a la revista LINCE. 

Forma parte del Proyecto Dual de Analítica de Negocios (UNIIE-UAdeO).

El script realiza scraping de múltiples páginas usando Selenium y paralelismo por hilos,
descargando los enlaces PDF encontrados y guardando los resultados en un archivo CSV.

Alumno: Carlos Sainz  
Creador: Mariana Verdugo
Unidad de Investigación e Innovación Educativa (UNIIE)
""" # Bloque de documentación (docstring) que describe el propósito y el contexto del script.

import csv # Importa el módulo para trabajar con archivos CSV.
import pandas as pd # Importa la librería pandas, esencial para manejo de datos (DataFrames).
import os # Importa el módulo os para interactuar con el sistema operativo (archivos y directorios).
import selenium # Importa la librería principal de Selenium para automatización del navegador.
from selenium import webdriver # Importa el módulo webdriver para controlar el navegador.
from selenium.webdriver.common.by import By # Importa By para localizar elementos por diferentes métodos.
from selenium.webdriver.common.keys import Keys # Importa Keys para simular teclas (como Enter, F5, etc.).
from selenium.webdriver.chrome.service import Service # Importa Service (necesario para configurar el ChromeDriver).
import time # Importa el módulo time para manejar pausas en la ejecución.
import threading # Importa el módulo threading para implementar concurrencia basada en hilos.
from threading import Thread # Importa específicamente la clase Thread para crear hilos.
from selenium.webdriver.chrome.options import Options # Importa Options para configurar el comportamiento del navegador Chrome.
from urllib.parse import unquote, urlparse, parse_qs # Importa funciones para analizar y manipular URLs.
import urllib3 # Importa la librería urllib3, usada aquí para desactivar advertencias.
from concurrent.futures import ThreadPoolExecutor, as_completed # Importa clases para gestionar un pool de hilos y resultados concurrentes.

import sys # Importa el módulo sys para interactuar con el entorno de ejecución de Python.

# Configura la salida de la consola para soportar caracteres UTF-8
sys.stdout.reconfigure(encoding='utf-8') # Reconfigura la codificación de la salida estándar a UTF-8.

# ================================
# CARGAR CSV Y CONFIGURACIÓN
# ================================ # Título de sección para organizar el código.

"""
Carga el archivo CSV que contiene las URLs de los artículos a procesar.  
Cada URL será visitada para intentar obtener los enlaces PDF.

El DataFrame se convierte en una lista de URLs válidas.
""" # Docstring que explica el objetivo del bloque.
df = pd.read_csv(r"C:\Users\Carlos\OneDrive\Desktop\git\mi-primer-repositorio-de-git\LinksEjemplos.csv", header=0) # Carga el archivo CSV especificado en un DataFrame de pandas.
df_p = pd.DataFrame(df) # Crea una copia (o reasigna) el DataFrame.
all_links = df_p["article_url"].dropna().astype(str).tolist() # Extrae la columna "article_url", elimina nulos, asegura que sean strings y las convierte a una lista.

# Desactiva advertencias SSL
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning) # Suprime las advertencias de solicitudes inseguras de urllib3.

# Cabecera que simula un navegador real
headers = { # Define un diccionario para simular las cabeceras de un navegador web real.
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/140.0.0.0 Safari/537.36", # User-Agent específico para evitar ser bloqueado.
}

# Configuración del navegador Chrome (modo headless)
chrome_options = Options() # Crea un objeto Options para personalizar el navegador Chrome.
chrome_options.add_argument("--headless=new") # Habilita el modo sin interfaz gráfica (headless).
chrome_options.add_argument("--disable-gpu")  # Deshabilita la aceleración por GPU (recomendado en headless).
chrome_options.add_argument("--no-sandbox") # Deshabilita el modo sandbox (útil en entornos Linux/servidor).
chrome_options.add_argument("--window-size=1920,1080") # Establece un tamaño de ventana virtual para asegurar el renderizado correcto.

# Lista para almacenar los resultados y un lock para evitar conflictos entre hilos
resultados_totales = [] # Inicializa una lista para almacenar todos los enlaces PDF encontrados.
lock = threading.Lock() # Crea un objeto Lock para sincronizar el acceso a 'resultados_totales' entre hilos.

# ================================
# PROGRESO AUTOMÁTICO
# ================================ # Título de sección para organizar el código.

"""
Permite continuar el scraping desde el último bloque procesado.  
Guarda y lee el progreso en un archivo "progress.txt".
""" # Docstring que explica la funcionalidad de guardar el progreso.
progress_file = r"C:\Users\Carlos\OneDrive\Desktop\git\mi-primer-repositorio-de-git\progress.txt" # Define la ruta del archivo que guarda el último bloque procesado.
batch_size = 10 # Define cuántas URLs se procesarán en cada grupo (bloque).

# Leer progreso anterior
if os.path.exists(progress_file): # Comprueba si el archivo de progreso existe.
    with open(progress_file, "r") as f: # Abre el archivo de progreso en modo lectura.
        start_batch = int(f.read().strip()) # Lee el número del último bloque y lo convierte a entero.
else: # Si el archivo de progreso no existe.
    start_batch = 0 # Inicializa el número de bloque de inicio en 0.

print(f"Último bloque completado: {start_batch}") # Imprime el número del bloque desde donde se reanudará.

# ================================
# FUNCIÓN DE SCRAPING
# ================================ # Título de sección para organizar el código.

def scrape_pdf(url): # Define la función principal que realiza el scraping de una URL.
    """
    Abre una URL en un navegador controlado por Selenium y busca todos los enlaces PDF.

    Parámetros:
    url (str): Dirección web del artículo o sitio.

    Retorna:
    None. Los resultados se guardan en la lista global 'resultados_totales'.
    """ # Docstring que describe la función, sus parámetros y lo que devuelve.
    driver = webdriver.Chrome(options=chrome_options) # Inicializa una nueva instancia del navegador Chrome con las opciones definidas.
    links = [] # Inicializa una lista local para los enlaces PDF de la URL actual.
    try: # Inicia un bloque try-except para manejar posibles errores durante el scraping.
        driver.get(url) # Navega a la URL proporcionada.
        print(f"Hilo {threading.current_thread().name} abriendo: {url}") # Imprime qué hilo está abriendo la URL.
        time.sleep(10) # Espera 10 segundos para asegurar que la página cargue completamente.

        # Scroll hasta el final
        scrolldown = driver.execute_script( # Obtiene la altura actual de la página y realiza un primer scroll.
            "window.scrollTo(0, document.body.scrollHeight);return document.body.scrollHeight;"
        )
        match = False # Variable booleana para controlar el bucle de scroll.
        while not match: # Bucle para hacer scroll progresivo hasta el final de la página.
            last_count = scrolldown # Guarda la altura anterior de la página.
            time.sleep(3) # Espera 3 segundos.
            scrolldown = driver.execute_script( # Hace scroll de nuevo y obtiene la nueva altura.
                "window.scrollTo(0, document.body.scrollHeight);return document.body.scrollHeight;"
            )
            if last_count == scrolldown: # Comprueba si la altura de la página ha dejado de cambiar (llegó al final).
                match = True # Si la altura no cambia, establece 'match' a True para salir del bucle.

        # Busca enlaces PDF en diferentes estructuras HTML comunes en revistas OJS
        pdfs1 = driver.find_elements(By.CLASS_NAME, "galley-link") # Busca elementos con clase 'galley-link'.
        pdfs2 = driver.find_elements(By.XPATH, "//a[@class='obj_galley_link']") # Busca enlaces con clase 'obj_galley_link' usando XPath.
        pdfs3 = driver.find_elements(By.XPATH, "//a[@class='btn btn-primary']") # Busca enlaces con clase 'btn btn-primary' usando XPath.
        pdfs4 = driver.find_elements(By.XPATH, "//a[@class='obj_galley_link pdf']") # Busca enlaces con clase 'obj_galley_link pdf' usando XPath.
        pdfs = pdfs1 + pdfs2 + pdfs3 + pdfs4 # Combina todas las listas de elementos encontrados.

        # Extrae los href (enlaces) válidos
        for pdf in pdfs: # Itera sobre cada elemento encontrado.
            p = pdf.get_attribute('href') # Obtiene el valor del atributo 'href' (el enlace).
            if p: # Verifica que el enlace no esté vacío.
                links.append(p) # Agrega el enlace válido a la lista local 'links'.

    except Exception as e: # Captura cualquier excepción que ocurra durante el proceso.
        print(f"Error en {url}: {e}") # Imprime el error junto con la URL donde ocurrió.
    finally: # El bloque finally se ejecuta siempre, independientemente de si hubo error o no.
        driver.quit() # Cierra el navegador de Selenium.
        with lock: # Adquiere el lock para asegurar el acceso seguro al recurso compartido.
            resultados_totales.extend(links) # Añade los enlaces encontrados a la lista global.
        print(f"Hilo {threading.current_thread().name} finalizado.") # Notifica que el hilo ha terminado su ejecución.


# ================================
# PROCESAR AUTOMÁTICAMENTE POR BLOQUES
# ================================ # Título de sección para organizar el código.

"""
Procesa las URLs en bloques definidos (batch_size).  
Cada bloque se ejecuta en paralelo con varios hilos para optimizar la velocidad.
Guarda los resultados parciales en un CSV después de cada bloque.
""" # Docstring que describe el proceso de ejecución por bloques.

num_batches = (len(all_links) // batch_size) + 1 # Calcula el número total de bloques necesarios.

for batch_num in range(start_batch, num_batches): # Itera desde el bloque de inicio hasta el último bloque.
    start = batch_num * batch_size # Calcula el índice de inicio del subconjunto de URLs.
    end = min(start + batch_size, len(all_links)) # Calcula el índice final del subconjunto, asegurando no exceder la lista.
    subset = all_links[start:end] # Extrae el subconjunto de URLs para el bloque actual.

    if not subset: # Comprueba si el subconjunto está vacío (significa que se han procesado todas las URLs).
        break # Sale del bucle si no hay más URLs para procesar.

    print(f"\nProcesando bloque {batch_num + 1}/{num_batches} ({start}-{end})...") # Muestra el progreso del bloque actual.

    resultados_totales.clear() # Limpia la lista de resultados para almacenar solo los del bloque actual.


    # Ejecuta los hilos concurrentemente
    with ThreadPoolExecutor(max_workers=4) as executor: # Crea un pool de 4 hilos para ejecutar las tareas concurrentemente.
        futures = {executor.submit(scrape_pdf, url): url for url in subset} # Envía cada URL al pool de hilos para su procesamiento.
        for future in as_completed(futures): # Itera sobre los resultados (futures) a medida que se completan.
            url = futures[future] # Obtiene la URL asociada al future completado.
            try: # Bloque try-except para manejar errores en los hilos.
                future.result() # Obtiene el resultado del future (o eleva una excepción si falló).
            except Exception as e: # Captura excepciones de la ejecución del hilo.
                print(f"Error en {url}: {e}") # Imprime el error.

    # Guardar progreso del bloque
    os.chdir(r"C:\Users\Carlos\OneDrive\Desktop\git\mi-primer-repositorio-de-git") # Cambia el directorio de trabajo actual.
    df_pdfs  = pd.DataFrame(resultados_totales) # Convierte los resultados del bloque en un DataFrame de pandas.
    df_pdfs.to_csv('PDFS_CORREOS2_Auto.csv', mode="a", header=False, index=True) # Guarda el DataFrame en el CSV en modo "append" (añadir).

    # Actualiza el progreso
    with open(progress_file, "w") as f: # Abre el archivo de progreso en modo escritura (sobrescribe).
        f.write(str(batch_num + 1)) # Escribe el número del bloque siguiente como el nuevo punto de partida.

    print(f"✅ Bloque {batch_num + 1} completado y guardado correctamente.") # Confirma la finalización del bloque.

print("\n🎉 Todos los bloques procesados con éxito.") # Mensaje de finalización del script.