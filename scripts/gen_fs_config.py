import os, stat, pathlib
W = pathlib.Path('/home/whiteman/outputs/googlebook-xun/work')
root = W/'gsi-root'
lines = ['/ 0 0 755']
n = 0
for dp, dirs, files in os.walk(root, followlinks=False):
    for name in list(dirs) + list(files):
        p = os.path.join(dp, name)
        rel = os.path.relpath(p, root)
        st = os.lstat(p)
        mode = st.st_mode & 0o7777
        lines.append(f'/{rel} 0 0 {mode:o}')
        n += 1
(W/'fs_config.text').write_text('\n'.join(lines) + '\n')
print('entries', n+1)
