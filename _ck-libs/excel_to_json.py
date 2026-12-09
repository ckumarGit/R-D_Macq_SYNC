import pandas as pd
import json
import os

excel_file = '/Users/ckuma2/Library/CloudStorage/OneDrive-MacquarieGroup/Dev/_Regression/snapshotD3/BkUp_Snapshot_tables_NonProd_16Oct2024.xlsx'
json_files_path = os.path.dirname(excel_file)

# Step 1: Read the Excel file
excel_data = pd.read_excel(excel_file, sheet_name=None)

# Step 2: Convert each sheet to JSON and save to file
for sheet_name, data in excel_data.items():
    json_file = os.path.join(json_files_path, f'{sheet_name}.json')
    print(f"Converting {sheet_name} to {json_file}")
    data.to_json(json_file, orient='records')