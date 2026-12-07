import sys,json
# even word timing across a window: words.py "text" start end
t=sys.argv[1].split(); a=float(sys.argv[2]); b=float(sys.argv[3])
print(json.dumps([{"t":round(a+i*(b-a)/len(t),2),"text":w} for i,w in enumerate(t)]))
