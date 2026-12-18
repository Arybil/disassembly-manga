# angr recipes

Setup (isolated venv, angr is heavy):

```bash
python3 -m venv ~/.venvs/angr && ~/.venvs/angr/bin/pip install angr
~/.venvs/angr/bin/python angr_template.py ./chal --stdin --len 32
```

## Symbolic stdin

```python
import angr, claripy
p = angr.Project("./chal", auto_load_libs=False)
inp = claripy.BVS("inp", 32 * 8)
st = p.factory.entry_state(stdin=angr.SimFileStream(name="stdin", content=inp))
for i in range(32):
    st.solver.add(inp.get_byte(i) >= 0x20, inp.get_byte(i) <= 0x7e)
sm = p.factory.simulation_manager(st)
sm.explore(find=lambda s: b"Correct" in s.posix.dumps(1),
           avoid=lambda s: b"Wrong" in s.posix.dumps(1))
print(sm.found[0].solver.eval(inp, cast_to=bytes))
```

## argv input

```python
arg = claripy.BVS("arg", 24 * 8)
st = p.factory.entry_state(args=["./chal", arg])
```

## Find by address (faster, avoids string-scan cost)

Read the success branch address from objdump (`0x401234`):

```python
sm.explore(find=0x401234, avoid=[0x401250])
# or multiple: find=[0x401234], avoid=[0x401250, 0x401260]
```

## Veritesting / state explosion

```python
sm = p.factory.simulation_manager(st, veritesting=True)
sm.explore(find=..., avoid=...)
```

Other levers: hook expensive helpers (`p.hook_symbol("strlen", angr.SIM_PROCEDURES["libc"]["strlen"])`),
replace `strcmp` with a SimProcedure, constrain length, or solve chunk-by-chunk
(when the check is byte-by-byte, add constraints as you find each prefix).

## Hooking a check function

```python
class MyCheck(angr.SimProcedure):
    def run(self, a, b):
        return self.state.solver.BVS("ok", 32)  # any return; constrain via find path
p.hook_symbol("check_license", MyCheck())
```

## Unicorn / concrete emulation (fast path)

```python
p = angr.Project("./chal", auto_load_libs=False)
st = p.factory.entry_state()
st.options.add(angr.options.UNICORN)
```
