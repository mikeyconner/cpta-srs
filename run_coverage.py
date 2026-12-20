# Statement coverage via stdlib trace (no external deps).
# Usage: py run_coverage.py  (run at project root; results in cover/)
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import trace, unittest

def run():
    suite = unittest.defaultTestLoader.discover('tests')
    unittest.TextTestRunner(verbosity=0).run(suite)

tracer = trace.Trace(count=True, trace=False,
                     ignoredirs=[sys.prefix, sys.exec_prefix])
tracer.runfunc(run)
tracer.results().write_results(show_missing=True, coverdir='cover')
print()
print("Done. See cover/*.cover - lines starting with '>>>>>>' were NOT executed.")