import importlib.util, random, math, sys
spec=importlib.util.spec_from_file_location('v3e','v3_explore.py'); m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
ev=m.build_events(rain_alt=True,rain_only=True)
MAIN={
 ("早稻","泡田","1972-04-13"):(0,10,1.0),
 ("早稻","生育期","1972-04-25"):(+3,4,1.0),
 ("早稻","生育期","1972-05-02"):(0,5,1.0),
 ("早稻","生育期","1972-06-10"):(-3,5,1.05),
 ("早稻","生育期","1972-06-16"):(-1,5,1.05),
 ("棉花","生育期","1972-05-01"):(-3,9,1.0),
 ("棉花","生育期","1972-07-29"):(0,9,1.0),
 ("棉花","生育期","1972-09-18"):(-1,10,1.05),
 ("中稻","泡田","1972-05-07"):(0,8,1.1),
 ("中稻","生育期","1972-05-26"):(-3,5,1.0),
 ("中稻","生育期","1972-06-04"):(-2,5,0.95),
 ("中稻","生育期","1972-06-10"):(0,5,1.0),
 ("中稻","生育期","1972-06-20"):(0,5,1.0),
 ("中稻","生育期","1972-07-02"):(+2,5,0.95),
 ("中稻","生育期","1972-07-08"):(+1,5,1.0),
 ("中稻","生育期","1972-07-14"):(0,4,1.0),
 ("中稻","生育期","1972-07-22"):(+3,4,1.0),
 ("中稻","生育期","1972-07-29"):(0,5,0.95),
 ("中稻","生育期","1972-08-10"):(-3,5,1.1),
 ("双季晚稻","泡田","1972-07-19"):(-1,7,0.95),
 ("双季晚稻","生育期","1972-07-27"):(0,5,0.95),
 ("双季晚稻","生育期","1972-08-01"):(+2,4,1.05),
 ("双季晚稻","生育期","1972-08-07"):(0,4,1.0),
 ("双季晚稻","生育期","1972-08-12"):(0,5,1.0),
 ("双季晚稻","生育期","1972-08-23"):(+1,4,1.0),
 ("双季晚稻","生育期","1972-08-27"):(+1,4,1.0),
 ("双季晚稻","生育期","1972-08-31"):(+1,5,1.0),
 ("双季晚稻","生育期","1972-09-06"):(0,5,0.95),
 ("双季晚稻","生育期","1972-09-12"):(-1,5,1.0),
 ("双季晚稻","生育期","1972-09-19"):(-3,5,1.0),
 ("双季晚稻","生育期","1972-09-30"):(-3,5,1.0),
}
def mk():
    st=m.make_state(ev)
    for e in st:
        key=(e['crop'],e['kind'],e['date'].isoformat())
        if key in MAIN:
            sh,T,mu=MAIN[key]
        else:
            sh,T,mu=(0,e['T'],1.0)
        T=max(e['lo'],min(e['hi'],T))
        e['shift'],e['Tnew'],e['mult']=sh,T,mu
    return st
QS=0.571
def cost(st):
    mt=m.metrics(st); v=m.same_crop_viol(st)
    pen=0.0
    if mt['peak']>1.15*QS: pen+=5000*(mt['peak']-1.15*QS)
    if mt['minnz']<0.35*QS: pen+=2000*(0.35*QS-mt['minnz'])
    if mt['q30']<QS: pen+=2000*(QS-mt['q30'])
    if mt['q30']>0.575: pen+=300*(mt['q30']-0.575)
    pen+=200*mt['short']+2000*v
    for e in st:
        pen+=0.02*abs(e['shift'])+1.0*max(0,e['shift'])-0.3*max(0,-e['shift'])
        pen+=0.02*abs(e['Tnew']-e['T'])+0.04*abs(e['mult']-1.0)/0.1
    return pen+0.2*mt['peak'],mt,v
random.seed(int(sys.argv[1]) if len(sys.argv)>1 else 1)
base=mk(); sc,mt,v=cost(base); print('start',round(sc,3),{k:(round(x,6) if isinstance(x,float) else x) for k,x in mt.items()},v)
best=(sc,[dict(e) for e in base],mt,v); cur=[dict(e) for e in base]; curc=sc
for it in range(40000):
    st=[dict(e) for e in cur]
    for _ in range(random.randint(1,3)):
        e=random.choice(st); r=random.random()
        if r<0.55: e['shift']=max(-3,min(3,e['shift']+random.choice([-1,1])))
        elif r<0.8: e['Tnew']=random.randint(e['lo'],e['hi'])
        else: e['mult']=random.choice([0.9,0.95,1.0,1.05,1.1])
    s2,m2,v2=cost(st)
    T=max(0.002,0.15*(1-it/40000))
    if s2<=curc or random.random()<math.exp((curc-s2)/T):
        cur=st; curc=s2
        if s2<best[0]: best=(s2,[dict(x) for x in st],m2,v2)
sc,st,mt,v=best
print('BEST',round(sc,4),{k:(round(x,6) if isinstance(x,float) else x) for k,x in mt.items()},'viol',v)
for e in st:
    key=(e['crop'],e['kind'],e['date'].isoformat())
    sh,T,mu=MAIN.get(key,(0,e['T'],1.0))
    if (e['shift'],e['Tnew'],e['mult'])!=(sh,T,mu):
        print(f"CHG {key}: ({sh:+d},{T},{mu}) -> ({e['shift']:+d},{e['Tnew']},{e['mult']})")
print("ALT_CORRECTIONS = {")
for e in st:
    print(f'    ("{e["crop"]}", "{e["kind"]}", "{e["date"].isoformat()}"): ({e["shift"]:+d}, {e["Tnew"]}, {e["mult"]}),')
print("}")
