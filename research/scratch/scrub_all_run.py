import json
import os
import sys

fpath = r'd:\Trust-AI\notebooks\ieee_backend_figures.ipynb'
out_py = r'd:\Trust-AI\notebooks\run_compliant_figures.py'

with open(fpath, encoding='utf-8') as f:
    nb = json.load(f)

c = 0
code_lines = []
for cell in nb['cells']:
    if cell['cell_type'] == 'code':
        ns = []
        for line in cell.get('source', []):
            if '.title(' in line or '.suptitle(' in line or '.set_title(' in line:
                line = '# ' + line
                c += 1
            ns.append(line)
            
            if 'plt.show()' in line or line.strip().startswith('%'):
                continue
            code_lines.append(line)
        cell['source'] = ns
        code_lines.append('\n\n')

with open(fpath, 'w', encoding='utf-8') as f:
    json.dump(nb, f, indent=1)

with open(out_py, 'w', encoding='utf-8') as f:
    f.writelines(code_lines)

print(f"\n[INFO] Commented out {c} title lines in notebook!")
print(f"[INFO] Executing regenerated ML pipeline script: {out_py}\n")
sys.stdout.flush()

os.environ['PYTHONIOENCODING'] = 'utf-8'
os.chdir(r'd:\Trust-AI\notebooks')
os.system(f'python {out_py}')
