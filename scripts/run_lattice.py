import os, sys
# add project root (…/erms) to sys.path so 'from erms_core...' always works
PROJECT_ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from erms_core.lattice import Lattice

if __name__ == "__main__":
    lattice = Lattice(n_nodes=1000)
    lattice.run(ticks=20)
    lattice.snapshot(r"C:/Eidos/database/erms/data/erms_snapshot.pkl")
    lattice.visualize()
