import sys,os
src,out=sys.argv[1],sys.argv[2]
os.makedirs(out,exist_ok=True)
pages=open(src,encoding='utf-8',errors='replace').read().split('\f')
for i,p in enumerate(pages,1):
    open(f"{out}/p{i:03d}.txt","w").write(p)
print(len(pages))
