"""Generate the README timing figure from checked simulator output."""
import csv
from pathlib import Path
import matplotlib.pyplot as plt

here = Path(__file__).resolve().parent
with (here / "results.csv").open() as stream:
    row = next(r for r in csv.DictReader(stream) if r["fault_frame"] == "100")
retry = int(row["v2_to_retry"])
assert retry == int(row["pio_to_retry"])
last = int(row["retry_last_sample_from_trigger"])
ink, red, blue, green = "#142c46", "#b53d29", "#255cb5", "#017860"
fig, axes = plt.subplots(2, 1, figsize=(10, 4.3))
fig.subplots_adjust(left=.06, right=.96, top=.78, bottom=.11, hspace=.46)
fig.text(.06,.90,"One bad bit on request 100",weight="bold",size=19,color=ink)
fig.text(.06,.832,"V2 and RP2040 PIO simulation   /   50 MHz   /   time from parity launch",size=11,color=ink)
for ax, end, events in [
    (axes[0], 86, [(0,4,red,"Trigger","80 ns"),(25,50,ink,"Bad bit read","0.50 µs"),
                   (50,retry,blue,"Idle","1.00 µs"),(retry,86,green,"Retry",f"{retry*.02:.2f} µs")]),
    (axes[1], last, [(0,retry,red,"Fault","0"),(retry,retry+400,blue,"Same command","0x25"),
                     (retry+400,last,green,"Clean reply","0x5560")])]:
    ax.set(xlim=(-2,end+2),ylim=(-1,1))
    ax.axis("off")
    ax.plot([0,end],[0,0],color="#d8e2ed",lw=6)
    for a,b,c,label,time in events:
        ax.plot([a,b],[0,0],color=c,lw=7,solid_capstyle="butt")
        x = a if ax==axes[0] else (a+b)/2
        align = "left" if a==0 else "center"
        ax.text(x,.29,label,ha=align,color=c,weight="bold",size=11)
        ax.text(x,-.55,time,ha=align,color=c,size=11)
axes[1].text(last,-.55,f"{last*.02:.2f} µs",ha="right",color=green,weight="bold")
fig.text(.06,.035,"Top shows the first 1.72 µs. Bottom ends at the final sample of the retry.",color=ink,size=10)
fig.savefig(here.parents[1]/"docs/figures/recovery.png",dpi=160)
