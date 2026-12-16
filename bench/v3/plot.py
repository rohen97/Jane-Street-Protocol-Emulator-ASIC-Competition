"""Render the two sweeps directly from the checked case-level records."""
import csv
from pathlib import Path
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

HERE = Path(__file__).resolve().parent
with (HERE/"trials.csv").open() as source:
    rows = list(csv.DictReader(source))


def series(group, value):
    tests = [r for r in rows if r["group"] == group]
    xs = sorted({int(r["setting"]) for r in tests})
    ys = []
    for x in xs:
        sample = [float(value(r)) for r in tests if int(r["setting"])==x]
        ys.append(100*sum(sample)/len(sample))
    return [20*x for x in xs],ys


ink,blue,amber,red = "#142c46","#00796b","#935006","#a62b4c"
fig, axes = plt.subplots(1,2,figsize=(12,4.7))
fig.subplots_adjust(left=.075,right=.97,bottom=.23,top=.73,wspace=.32)
fig.text(.04,.90,"Two ways a good reply can go wrong",color=ink,size=19,weight="bold")
fig.text(.04,.82,"Same pin traces, 50 MHz system clock   /   digital simulation",color=ink,size=11)
for ax,heading,xlabel in zip(axes,["Clean next transaction","Rejected parity sample"],
                               ["Time deselected (ns)","Extra delay on the final bit (ns)"]):
    ax.set_title(heading,color=ink,weight="bold",loc="left")
    ax.set_ylim(-6,108)
    ax.yaxis.set_major_formatter(PercentFormatter(decimals=0))
    ax.set_yticks([0,25,50,75,100])
    ax.grid(axis="y",alpha=.22)
    ax.set_xlabel(xlabel)
    ax.spines[["top","right","left"]].set_visible(False)
    ax.tick_params(length=0,pad=6)
x,y=series("cut_gap",lambda r:r["v3_good"])
axes[0].set_xscale("log",base=2)
axes[0].set_xticks(x,labels=x)
axes[0].plot(x,y,"o-",color=blue,lw=3,label="V3")
axes[0].plot(*series("cut_gap",lambda r:bool(r["pio_next_valid_ticks"])),
             "s--",color=amber,lw=2,markerfacecolor="white",label="PIO polling")
axes[0].legend(loc="center right",frameon=False)
x,y=series("added_ticks",lambda r:r["parity_rejected_both"])
axes[1].plot(x,y,"o-",color=red,lw=2.5,label="V3 and PIO")
axes[1].set_xticks(x)
axes[1].legend(loc="upper left",frameon=False)
fig.text(.075,.04,"30 cuts per gap   /   log time axis",color=ink)
fig.text(.58,.04,"20 sample times per delay   /   programmed skew",color=ink)
fig.savefig(HERE/"sweeps.png",dpi=155)
