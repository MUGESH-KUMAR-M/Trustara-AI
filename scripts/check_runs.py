import json
try:
    with open('results/drift_detection_raw.json', 'r') as f:
        d = json.load(f)
    print("Completed runs:", len(d.get('results', [])))
except Exception as e:
    print(e)
