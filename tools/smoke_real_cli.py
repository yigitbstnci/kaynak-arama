"""Run a small real-model CLI flow; not the frozen quality/platform acceptance."""
import argparse
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import time


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--model-dir', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    started_at = datetime.now(timezone.utc).isoformat()
    project = Path(__file__).resolve().parents[1]
    code_hashes = {str(p.relative_to(project)): hashlib.sha256(p.read_bytes()).hexdigest() for p in (project/"src/kaynak_arama").glob("*") if p.is_file()}
    model_spec = json.loads((project/"src/kaynak_arama/model_spec.json").read_text())
    records = []
    model = str(Path(args.model_dir).resolve())
    env = {**os.environ, 'PYTHONPATH': str(project/'src'),
           'PYTHONDONTWRITEBYTECODE': '1', 'HF_HUB_OFFLINE': '1',
           'TRANSFORMERS_OFFLINE': '1', 'TOKENIZERS_PARALLELISM': 'false'}
    def run(*arguments):
        start = time.perf_counter()
        result = subprocess.run([sys.executable, '-B', '-m', 'kaynak_arama', *arguments],
                                env=env, capture_output=True, text=True, timeout=240)
        record = {'operation': arguments[0], 'elapsed_seconds': time.perf_counter()-start,
                  'exit_code': result.returncode, 'stderr': result.stderr}
        try:
            record['result'] = json.loads(result.stdout)
        except ValueError:
            record['stdout'] = result.stdout
        records.append(record)
        if result.returncode != 0:
            output = Path(args.output); output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(json.dumps({'status':'failed','started_at_utc':started_at,'source_sha256':code_hashes,'operations':records},ensure_ascii=False,indent=2)+'\n')
            raise RuntimeError(f'{arguments[0]} failed: {result.stdout} {result.stderr}')
        return record['result']
    with tempfile.TemporaryDirectory(prefix='kaynak-arama-smoke-') as temporary:
        root = Path(temporary)/'archive';root.mkdir()
        index = Path(temporary)/'index'
        fixtures = {
            'storage.md': 'The storage decision is SQLite. We chose SQLite for local transactions and a persistent index.\r\n',
            'depolama.txt': 'Depolama kararı SQLite oldu. Yerel işlemler ve kalıcı indeks için SQLite seçildi.\r\n',
            'garden.md': 'The garden has roses and apple trees. It needs water in summer.\n',
            'weather.txt': 'Bugün hava güneşli, yarın yağmur bekleniyor.\n',
        }
        for name, content in fixtures.items(): (root/name).write_bytes(content.encode('utf-8'))
        built = run('index','--root',str(root),'--index',str(index),'--model-dir',model)
        assert built['documents']==4
        found = run('search','--index',str(index),'--query','Yerel depolama için hangi veritabanı seçildi?','--model-dir',model)
        assert len(found['results'])==4 and len({r['source_id'] for r in found['results']})==4
        assert found['results'][0]['relative_path'] in {'storage.md','depolama.txt'}
        for row in found['results']:
            raw=Path(row['path']).read_bytes();text=raw.decode('utf-8')
            assert hashlib.sha256(raw).hexdigest()==row['content_sha256']
            assert text[row['start']:row['end']]==row['excerpt']
        selected = found['results'][0]
        read = run('read-source','--index',str(index),'--source-id',selected['source_id'])
        assert read['status']=='current' and read['text']==fixtures[selected['relative_path']]
        unchanged = run('update','--root',str(root),'--index',str(index),'--model-dir',model)
        assert unchanged['encoded_chunks']==0 and unchanged['snapshot_id']==built['snapshot_id']
        (root/'garden.md').write_bytes(b'The garden now grows tomatoes.\n')
        updated = run('update','--root',str(root),'--index',str(index),'--model-dir',model)
        assert updated['modified_documents']==1 and updated['encoded_chunks']>0
        repeated = run('search','--index',str(index),'--query','Yerel depolama için hangi veritabanı seçildi?','--model-dir',model)
        assert repeated['results'][0]['relative_path'] in {'storage.md','depolama.txt'}
        # Temporary root paths are irrelevant to reproducibility and are removed.
        def portable(value):
            if isinstance(value,dict):return {k:portable(v) for k,v in value.items()}
            if isinstance(value,list):return [portable(v) for v in value]
            if isinstance(value,str):
                for path, label in ((root, '<SMOKE_ARCHIVE>'), (index, '<SMOKE_INDEX>')):
                    value = value.replace(str(path.resolve()), label).replace(str(path), label)
                return value
            return value
        assert all(hashlib.sha256((project/name).read_bytes()).hexdigest()==h for name,h in code_hashes.items()), 'Product code changed during smoke run'
        report={'status':'passed','started_at_utc':started_at,'source_sha256':code_hashes,'model_revision':model_spec['revision'],'scope':'small synthetic CLI smoke; not final quality, clean-platform or MCP acceptance',
                'execution':'sys.executable -B -m kaynak_arama; PYTHONPATH=<PROJECT>/src',
                'python':platform.python_version(),'platform':platform.platform(),'machine':platform.machine(),
                'packages':{n:importlib.metadata.version(n) for n in ['kaynak-arama','numpy','torch','transformers','sentence-transformers']},
                'fixture_sha256':{n:hashlib.sha256(t.encode()).hexdigest() for n,t in fixtures.items()},
                'operations':portable(records)}
        output=Path(args.output);output.parent.mkdir(parents=True,exist_ok=True)
        output.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        print(json.dumps({'status':'passed','operations':len(records),'output':str(output)},ensure_ascii=False))

if __name__=='__main__':main()
