"""Private actual-run Oracle; scientific notebook bytes are not edited."""
from pathlib import Path
import os
import shutil
import sys
import tempfile


def main():
    source = Path(__file__).resolve().parent / 'golden' / 'eligibility_analysis.ipynb'
    workspace = Path(os.environ.get('WORKSPACE_DIR', '/app/workspace')).resolve()
    output = Path(os.environ.get('OUTPUT_DIR', '/app/output')).resolve()
    if not (workspace / 'sipp1991.dta').is_file():
        raise FileNotFoundError(workspace / 'sipp1991.dta')
    output.mkdir(parents=True, exist_ok=True)
    if any(output.iterdir()):
        raise RuntimeError('Oracle requires an empty output directory; no precomputed artifacts may be reused')
    # Scratch is outside output. All mutable notebook/kernel/font caches are scoped here.
    with tempfile.TemporaryDirectory(prefix='causal06-', dir=output.parent) as temp:
        scratch = Path(temp)
        mapping = {
            'HOME': 'home', 'XDG_CACHE_HOME': 'cache', 'XDG_CONFIG_HOME': 'config',
            'JUPYTER_DATA_DIR': 'jupyter/data', 'JUPYTER_RUNTIME_DIR': 'jupyter/runtime',
            'JUPYTER_CONFIG_DIR': 'jupyter/config', 'IPYTHONDIR': 'ipython',
            'MPLCONFIGDIR': 'matplotlib', 'TMPDIR': 'tmp',
        }
        for name, relative in mapping.items():
            directory = scratch / relative
            directory.mkdir(parents=True, exist_ok=True)
            os.environ[name] = str(directory)
        os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
        os.environ['MPLBACKEND'] = 'Agg'
        os.environ['WORKSPACE'] = str(workspace)
        os.environ['OUTPUT_DIR'] = str(output)
        # Import after redirecting every cache, and explicitly bind the kernel interpreter.
        import json
        import nbformat
        from nbclient import NotebookClient
        from jupyter_client import KernelManager
        kernel_dir = Path(os.environ['JUPYTER_DATA_DIR']) / 'kernels' / 'python3'
        kernel_dir.mkdir(parents=True)
        (kernel_dir / 'kernel.json').write_text(json.dumps({
            'argv': [sys.executable, '-m', 'ipykernel_launcher', '-f', '{connection_file}'],
            'display_name': 'Python 3', 'language': 'python',
        }), encoding='utf-8')
        candidate = output / source.name
        shutil.copyfile(source, candidate)
        notebook = nbformat.read(candidate, as_version=4)
        for cell in notebook.cells:
            if cell.cell_type == 'code':
                cell.outputs = []
                cell.execution_count = None
                cell.metadata.pop('execution', None)
        # Persist the cleared candidate first; final write below serializes fresh outputs.
        nbformat.write(notebook, candidate)
        km = KernelManager(kernel_name='python3')
        km.kernel_spec.argv = [sys.executable, '-m', 'ipykernel_launcher', '-f', '{connection_file}']
        try:
            NotebookClient(notebook, km=km, timeout=1800,
                           resources={'metadata': {'path': str(output)}}).execute()
        finally:
            if km.has_kernel:
                km.shutdown_kernel(now=True)
        nbformat.write(notebook, candidate)
        if not (output / 'retirement_study.docx').is_file():
            raise RuntimeError('Executed notebook did not generate the required DOCX')
        if any(c.cell_type == 'code' and (c.execution_count is None or
               any(o.output_type == 'error' for o in c.outputs)) for c in notebook.cells):
            raise RuntimeError('Notebook execution is incomplete')
        print('Generated retirement_study.docx and fully executed eligibility_analysis.ipynb')


if __name__ == '__main__':
    main()
