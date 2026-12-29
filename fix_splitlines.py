content = open('build_scene2_fix_kernel.py').read()
content = content.replace('cell2_code.splitlines()', "[line + '\\n' for line in cell2_code.splitlines()]")
open('build_scene2_fix_kernel.py', 'w').write(content)
print('Fixed')
