"""Private launcher: recompute the accepted notebook; never copy its cached answers."""
import os
from pathlib import Path
import sys
import nbformat
from nbclient import NotebookClient
from jupyter_client import KernelManager


def main():
    source = Path(sys.argv[1]).resolve()
    output = Path(os.environ['OUTPUT_DIR']).resolve()
    target = output / 'reopening_analysis.ipynb'
    # The accepted computational/presentation source is unchanged; discard stale execution.
    notebook = nbformat.read(source, as_version=4)
    for cell in notebook.cells:
        if cell.cell_type == 'code':
            cell.outputs = []
            cell.execution_count = None
            cell.metadata.pop('execution', None)
    nbformat.write(notebook, target)
    manager = KernelManager(kernel_name='python3')
    manager.kernel_spec.argv = [sys.executable, '-m', 'ipykernel_launcher', '-f', '{connection_file}']
    try:
        NotebookClient(notebook, km=manager, timeout=1800,
                       resources={'metadata': {'path': str(output)}}).execute()
        nbformat.write(notebook, target)
    finally:
        if manager.has_kernel:
            manager.shutdown_kernel(now=True)
    errors = [o for c in notebook.cells if c.cell_type == 'code'
              for o in c.outputs if o.output_type == 'error']
    if errors:
        raise RuntimeError('Notebook contains execution errors')
    pdf = output / 'reopening_report.pdf'
    if not pdf.is_file() or not pdf.read_bytes().startswith(b'%PDF-'):
        raise RuntimeError('Recalculation did not produce a PDF')
    print('Recalculated PDF and serialized executed notebook from public inputs.')


if __name__ == '__main__':
    main()
