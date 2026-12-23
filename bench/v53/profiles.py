"""Synthetic deployment sensitivities. Statistical unit = one fresh episode."""
from lab import Lab
import random, math

lab=Lab()
for label,half,gap in [('nominal',500,1000),('tight',200,40),('overclock',160,40)]:
    rng=random.Random(53007)
    n=100
    k=sum(lab.pair(half+rng.randint(-10,10),gap+rng.randint(-5,5),
                   rng.randint(1,15),phase=rng.randint(1,19))['ok'] for _ in range(n))
    p=k/n
    z=1.96
    center=p+z*z/(2*n)
    delta=z*math.sqrt((p*(1-p)+z*z/(4*n))/n)
    print(label,k,n,'Wilson 95%',*[round(x/(1+z*z/n),4) for x in (center-delta,center+delta)])
