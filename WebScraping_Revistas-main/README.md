# WebScraping_Revistas

## 🧩 Propósito

Este script automatiza la extracción de enlaces a archivos PDF desde una lista de URLs de artículos o revistas científicas.  
Está diseñado para procesar grandes volúmenes de páginas mediante Selenium y multihilo, guardando los resultados en un archivo CSV.

Forma parte del **Proyecto Dual de Analítica de Negocios (UNIIE-UAdeO)**.

---

## Requisitos

- Python 3.10 o superior
- Librerías necesarias:
  - pandas
  - selenium
  - urllib3
  - concurrent.futures (módulo estándar de Python)

Instalación de librerías:

````bash
pip install pandas selenium urllib3

---

## Ejemplos de uso
1. Guarda tus enlaces en un archivo CSV llamado LinksEjemplos.csv con una columna article_url.

2. Ajusta las rutas de los archivos en el script (LinksEjemplos.csv y progress.txt).

3. Ejecuta el archivo:
WebScrapin_PDFs_Auto.py

## Estructura del código
1. Carga y configuración inicial
	-Lee las URLs desde un archivo CSV.

	-Define opciones del navegador (modo headless).

2. Control de progreso automático

	-Usa progress.txt para continuar desde el último bloque procesado.

3. Función scrape_pdf(url)

	-Abre la página con Selenium.

	-Desplaza hasta el final para cargar todo el contenido.

	-Busca enlaces PDF por diferentes selectores.

	-Añade los resultados a la lista global protegida por threading.Lock.

4. Ejecución por lotes (bloques)

	-Procesa grupos de 10 URLs por bloque.

	-Usa ThreadPoolExecutor para paralelizar el scraping.

	- Guarda resultados parciales en CSV tras cada bloque.

## Errores comunes y soluciones
#### selenium.common.exceptions.WebDriverException
	-No se encuentra el controlador de Chrome
	-Instala el ChromeDriver y asegúrate de que sea compatible con tu versión de Chrome.

#### FileNotFoundError
	-Ruta incorrecta del archivo CSV
	-Revisa la variable df = pd.read_csv(...)

#### Access denied o Forbidden
	-El sitio bloquea bots
	-Aumenta el tiempo de espera o usa un User-Agent distinto.

------------
------------

# Extract_Emails_ORCIDs_Auto.py

## 🧩 Propósito
Este script automatiza la extracción de **correos electrónicos** y **ORCID** de artículos científicos en formato PDF.
Procesa las URLs de los artículos en bloques de 10, usando Selenium y PyMuPDF para analizar tanto el visor web como el contenido del PDF.

Forma parte del **Proyecto Dual de Analítica de Negocios (UNIIE-UAdeO)**.

---

## ⚙️ Requisitos
- Python 3.10 o superior
- Librerías necesarias:
  - pandas
  - selenium
  - PyMuPDF (`fitz`)
  - requests
  - urllib3
  - concurrent.futures (incluida en Python estándar)

Instalación de dependencias:
```bash
pip install pandas selenium PyMuPDF requests urllib3
````


# 🧩 Corregir_UTF8 — Reparador de archivos CSV con texto mal codificado

Este script en Python corrige **errores de codificación UTF-8 / Latin-1** que provocan
caracteres dañados como `Ã³`, `Ã±`, `Ã¡` o `Â`.  
Es útil cuando los archivos CSV se han abierto o guardado incorrectamente desde Excel,
bases de datos, o procesos de web scraping.

###Requisitos

-Python 3.9 o superior
-Módulos estándar (os)