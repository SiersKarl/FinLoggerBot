import os
from dotenv import load_dotenv
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build
import gspread
from datetime import date 

load_dotenv()

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]

hoy = date.today().strftime("%d-%m")

class FinanceSheetClient:
    def __init__(self, credentials_path: str | None = None, sheet_key: str | None = None):
        #self.credentials_path = os.getenv("GOOGLE_CREDENTIALS_PATH")
        self.sheet_key = os.getenv("GOOGLE_SHEET_KEY")
        self.credentials_path = os.getenv("key.json") #This is for deploy on render

        if not self.credentials_path or not self.sheet_key:
            raise ValueError("Faltan GOOGLE_CREDENTIALS_PATH o GOOGLE_SHEET_KEY en el entorno.")

        self.creds = Credentials.from_service_account_file(
            self.credentials_path, scopes=SCOPES
        )
        self.client = gspread.authorize(self.creds)
        self.service = build("sheets", "v4", credentials=self.creds)

    def _obtener_tasa(self, sheet_name: str, cell: str, unformatted: bool = True):
        """
        Obtiene el valor de una celda puntual (ej. 'C8') en la pestaña indicada.
        Si unformatted=True, devuelve el valor crudo (float/int) en lugar de texto formateado.
        """
        render_option = "UNFORMATTED_VALUE" if unformatted else "FORMATTED_VALUE"
        respuesta = (
            self.service.spreadsheets()
            .values()
            .get(
                spreadsheetId=self.sheet_key,
                range=f"'TDC'!C8",
                valueRenderOption=render_option,
            )
            .execute()
        )
        valores = respuesta.get("values", [])
        if not valores or not valores[0]:
            return None
        return valores[0][0]

    def _construir_fila(self, tipo: str, next_row: int, datos: dict) -> list:
        formula_amount_usd = (
            f'=IF(D{next_row} <> "",ROUNDUP((C{next_row}/D{next_row})+E{next_row},2),E{next_row})'
        )

        date = datos.get("fecha")

        if date.strip() == "":
            date = hoy

        tasa_raw = datos.get("tasa")
        montobs = datos.get("monto_bs")
        if montobs is None or str(montobs).strip() == "":
            tasa_final = tasa_raw
        else:
            tasa_final = self._obtener_tasa("TDC","C8") or ""

        if tipo == "Income":
            return [
                date,
                datos.get("item", ""),
                datos.get("monto_bs", ""),
                tasa_final,
                datos.get("monto_usd", ""),
                formula_amount_usd,
                datos.get("detail", ""),
            ]

        if tipo == "Expenses":
            return [
                date,
                datos.get("item", ""),
                datos.get("monto_bs", ""),
                tasa_final,
                datos.get("monto_usd", ""),
                formula_amount_usd,
                datos.get("detail", ""),
                datos.get("type", ""),
                datos.get("Cashea", ""),
                datos.get("TDC", ""),
            ]

        raise ValueError(f"Tipo no soportado: {tipo}. Usa 'Income' o 'Expenses'.")

    def registrar_movimiento(self, tipo: str, datos: dict) -> dict:
        sheet_name = tipo
        table_name = tipo

        spreadsheet = (
            self.service.spreadsheets()
            .get(
                spreadsheetId=self.sheet_key,
                ranges=[sheet_name],
                fields="sheets(properties.title,tables)",
            )
            .execute()
        )


        tables = spreadsheet["sheets"][0].get("tables", [])
        #print(tables)
        target_table = next((t for t in tables if t.get("name") == table_name), None)

        if not target_table:
            raise LookupError(f"No se encontró la tabla '{table_name}' en '{sheet_name}'.")

        endrow = target_table["range"]["endRowIndex"]
        endcolumn = target_table["range"]["endColumnIndex"]

        last_cell = gspread.utils.rowcol_to_a1(endrow, endcolumn)
        next_row = endrow + 1
        table_range = f"'{sheet_name}'!A{endrow}:{last_cell}"
        #table_range = f"'Expenses'!A504:J504"

        nueva_fila = self._construir_fila(tipo=tipo, next_row=next_row, datos=datos)

        return (
            self.service.spreadsheets()
            .values()
            .append(
                spreadsheetId=self.sheet_key,
                range=table_range,
                valueInputOption="USER_ENTERED",
                insertDataOption="INSERT_ROWS",
                body={"values": [nueva_fila]},
            )
            .execute()
        )


#Ejemplo de uso (luego reemplaza 'datos' con lo que entregue tu bot):
if __name__ == "__main__":
    finance_client = FinanceSheetClient()

    datos_ejemplo = {
        "fecha": "28/11",
        "item": "Internet",
        "monto_bs": "60000.00",
        "tasabcv": '',
        "monto_usd": '',
        "detail": "Test de bot",
        "type": "",
        "Cashea": "-30",
        "TDC": "bnc",
    }

    res = finance_client.registrar_movimiento("Expenses", datos_ejemplo)
