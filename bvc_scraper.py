import os
from datetime import date
import pandas as pd
import gspread
from google.oauth2.service_account import Credentials
from playwright.sync_api import sync_playwright
from dotenv import load_dotenv

load_dotenv()

credentials_info_bvc = {
    "type": os.getenv("BVC_TYPE", "service_account"),
    "project_id": os.getenv("BVC_PROJECT_ID"),
    "private_key_id": os.getenv("BVC_PRIVATE_KEY_ID"),
    "private_key": os.getenv("BVC_PRIVATE_KEY"),
    "client_email": os.getenv("BVC_CLIENT_EMAIL"),
    "client_id": os.getenv("BVC_CLIENT_ID"),
    "auth_uri": os.getenv("BVC_AUTH_URI", "https://accounts.google.com/o/oauth2/auth"),
    "token_uri": os.getenv("BVC_TOKEN_URI", "https://oauth2.googleapis.com/token"),
    "auth_provider_x509_cert_url": os.getenv(
        "BVC_AUTH_PROVIDER_X509_CERT_URL", "https://www.googleapis.com/oauth2/v1/certs"
    ),
    "client_x509_cert_url": os.getenv("BVC_CLIENT_X509_CERT_URL"),
    "universe_domain": os.getenv("BVC_UNIVERSE_DOMAIN", "googleapis.com"),
}

if not all([
    credentials_info_bvc["project_id"],
    credentials_info_bvc["private_key_id"],
    credentials_info_bvc["private_key"],
    credentials_info_bvc["client_email"],
    credentials_info_bvc["client_id"],
]):
    raise ValueError("Faltan variables de entorno obligatorias de la cuenta de servicio.")

def clean_numeric(value: str) -> float:
    if not value:
        return 0.0
    try:
        clean_val = value.strip().replace('.', '').replace(',', '.')
        return float(clean_val)
    except ValueError:
        return 0.0

def run_bvc_etl() -> str:
    """Extracts BVC prices and updates Google Sheets. Returns a status message."""
    hoy = date.today().strftime("%d-%m-%Y")
    tabla_cotizaciones = []

    # Context manager guarantees browser closes even if an error occurs
    with sync_playwright() as pw:
        browser = pw.firefox.launch(headless=True, slow_mo=2000)
        try:
            page = browser.new_page()
            page.goto("https://www.bolsadecaracas.com", timeout=60000)

            elements = page.query_selector_all('xpath=//*[@data-simb]')
            tickers = [
                el.get_attribute('data-simb')
                for el in elements
                if el.get_attribute('data-simb')
            ]

            for empresa in tickers:
                try:
                    base_xpath = f'//tr[@data-simb="{empresa}"]'
                    data = {
                        'Fecha Cotizacion': hoy if len(tabla_cotizaciones) == 0 else "",
                        'Ticker': page.text_content(f'xpath={base_xpath}/td[3]').strip(),
                        'Precio Compra': clean_numeric(page.text_content(f'xpath={base_xpath}/td[4]')),
                        'Volumen Compra': clean_numeric(page.text_content(f'xpath={base_xpath}/td[5]')),
                        'Precio Venta': clean_numeric(page.text_content(f'xpath={base_xpath}/td[6]')),
                        'Volumen Venta': clean_numeric(page.text_content(f'xpath={base_xpath}/td[7]'))
                    }
                    tabla_cotizaciones.append(data)
                except Exception:
                    # Skip tickers without valid row data
                    continue
        finally:
            browser.close()

    if not tabla_cotizaciones:
        return "⚠️ No quotes were extracted from BVC."

    # Google Sheets Upload using BVC_Sheet_Token
    #credentials_path = "/home/karlsiers/KarlCoding/FinanceLogger/Credential.json"
    credentials_path = credentials_info_bvc
    credentials_path["private_key"] = credentials_path["private_key"].replace("\\n", "\n")
    sheet_key = os.getenv("BVC_Sheet_Token")

    if not credentials_path or not sheet_key:
        raise ValueError("Missing BVC_CREDENTIALS_PATH or BVC_Sheet_Token in .env")

    scopes = ["https://www.googleapis.com/auth/spreadsheets"]
    creds = Credentials.from_service_account_info(credentials_path, scopes=scopes)
    client = gspread.authorize(creds)

    sheet = client.open_by_key(sheet_key)
    worksheet = sheet.worksheet("BVC - Prices")

    df = pd.DataFrame(tabla_cotizaciones)
    df['Precio Venta'] = pd.to_numeric(df['Precio Venta'], errors='coerce').fillna(0.0)

    valores = df[['Fecha Cotizacion', 'Ticker', 'Precio Venta']].values.tolist()
    rango = f'A2:C{len(valores) + 1}'

    worksheet.update(valores, rango)
    return f"✅ BVC prices updated ({len(valores)} tickers recorded for {hoy})."
