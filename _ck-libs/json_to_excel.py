#Convert json to excel
import json
import pandas as pd

json_file = '/Users/ckuma2/Downloads/test_runner_config_backup16Oct2024.json'
# Step 1: Read the JSON file
with open(json_file, 'r') as file:
    data = json.load(file)

# Step 2: Convert JSON to DataFrame
df = pd.DataFrame(data)

# Step 3: Write DataFrame to Excel
df.to_excel(json_file.replace('.json','.xlsx'), index=False)