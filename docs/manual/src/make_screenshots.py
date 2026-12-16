import sys,math,random,datetime as dt,os
repo,out=sys.argv[1:3]; sys.path.insert(0,repo); sys.dont_write_bytecode=True
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QApplication
QApplication.setAttribute(Qt.AA_EnableHighDpiScaling,True);QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps,True)
app=QApplication(sys.argv[:1])
from openqcm.gui.style import STYLESHEET,load_fonts
import openqcm.gui.sidebar as sb, openqcm.gui.main_window as mw, openqcm.data_model as dm
app.setFont(load_fonts());app.setStyleSheet(STYLESHEET)
class Clock(dt.datetime):
    cur=dt.datetime(2026,12,16,10,0,0)
    @classmethod
    def now(cls,tz=None): return cls.cur
dm.datetime=Clock; mw.datetime=Clock
sb.list_serial_ports=lambda:[("COM5","TWIN · SN 12345670",True)]
random.seed(4)
class FakeSerial:
    def write(s,t): pass
    def stop(s): pass
class FakeCSV:
    is_open=False; filepath="openQCM_TWIN_20261216_100510.csv"; row_count=0
    def enqueue(s,*a): s.row_count+=1
    def close(s): s.is_open=False; return s.filepath,s.row_count
def new():
    w=mw.MainWindow(); w._tick.stop(); w.setAttribute(Qt.WA_DontShowOnScreen,True); w.resize(1320,840); w.show()
    w.sidebar.refresh_ports(); return w
def pump(n=6):
    for _ in range(n): app.processEvents()
def save(w,name):
    w._on_tick(); pump(); w.grab().save(f"{out}/{name}.png"); print(name)
def connect(w):
    w._serial=FakeSerial(); w._port="COM5"; w._last_f_time=None
    w.sidebar.set_connected(True); w._set_pill(w.conn_pill,"●  Connected  ·  COM5","ok"); w._set_status("Waiting for data…")
w=new(); save(w,"start")
connect(w); w._csv_logger=FakeCSV(); w._on_data("#TEC ON"); w._on_data("RT?=25000")
def mass(t):   # two deposition steps
    m=0
    for t0,a,tau in((900,42,110),(1700,31,90)):
        if t>t0: m+=a*(1-math.exp(-(t-t0)/tau))
    return m
T=27.6
for i in range(2400):
    Clock.cur=dt.datetime(2026,12,16,10,0,0)+dt.timedelta(seconds=i)
    drift=14*math.exp(-i/260)+2.2*math.sin(i/410)
    f1=9996842+drift-mass(i)+random.gauss(0,.7); f2=10001317+drift*1.02+random.gauss(0,.7)
    w._on_data(f"F{round(f1)},{round(f2)},{round(f2)-round(f1)}")
    T=25+2.6*math.exp(-i/75)*math.cos(i/60)
    w._on_data(f"C{31.2+1.9*(1-math.exp(-i/500))+random.gauss(0,.03):.3f}")
    w._on_data(f"T{round(T*1000+random.gauss(0,2))}"); w._on_data(f"I{round(210+430*math.exp(-i/75)*math.cos(i/60)+random.gauss(0,3))}")
    w._on_data(f"S{int(i>330)}"); w._on_data("E0")
    if i==310: w._csv_logger.is_open=True; w._rec_start=Clock.cur; w.sidebar.set_logging(True)
    if i==600: w._apply_tare()
w._set_status("Acquiring"); save(w,"qcm")
w.tabs.setCurrentIndex(1); inner=w.temp_tab.findChildren(mw.QTabWidget)[0]; print([inner.tabText(i) for i in range(inner.count())])
for i in range(inner.count()):
    inner.setCurrentIndex(i); pump(); w.temp_tab.autoscale(); save(w,"temp_"+("board" if "oard" in inner.tabText(i) else "peltier"))
w2=new(); connect(w2)
for i in range(30):
    Clock.cur+=dt.timedelta(seconds=1); w2._on_data(f"F{10001317+i%2},{9996842+i%2},0")
pump(); w2._swap_box.grab().save(f"{out}/swap.png")
os._exit(0)
