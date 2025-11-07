# ===============================
# Makefile - Web Scrapin
# ===============================

# Instala todas las dependencias necesarias
install:
	pip install -r requirements.txt

# Ejecuta el script principal de scraping
scrape:
	python WebScrapin_PDFs_Auto.py

