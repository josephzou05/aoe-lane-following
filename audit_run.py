import argparse
import csv
import math
import sqlite3
import struct
from pathlib import Path
from bisect import bisect_left,bisect_right
from decimal import Decimal
parser = argparse.ArgumentParser(description="Audit camera and ROS telemetry alignment")
parser.add_argument("run", type=Path)
parser.add_argument("--output", type=Path, required=True)
args = parser.parse_args()
p = args.run
def aligned(offset,n):
 return 4+((offset-4+n-1)//n)*n
def string_end(b,offset):
 offset=aligned(offset,4)
 size,=struct.unpack_from('<I',b,offset)
 return offset+4+size
def decode(b,odom):
 assert b[:2]==b'\x00\x01'
 pos=string_end(b,12)
 if odom:
  return struct.unpack_from('<d',b,aligned(string_end(b,pos),8)+43*8)
 steering,_,speed=struct.unpack_from('<fff',b,aligned(pos,4))
 return steering,speed
with sqlite3.connect((p/'bag/bag_0.db3').resolve().as_uri()+'?mode=ro',uri=True) as c:
 def samples(name,odom):
  return [(t,*decode(b,odom)) for t,b in c.execute('select timestamp,data from messages join topics on topics.id=messages.topic_id where name=? order by timestamp',(name,))]
 cmd,odom=samples('/ackermann_cmd',False),samples('/odom',True)
ct,ot=[x[0] for x in cmd],[x[0] for x in odom]
with (p/'frames.csv').open() as f:
 frames=list(csv.DictReader(f))
out=[]
for row in frames:
 t=int(Decimal(row['wall_time'])*10**9)
 i,j=bisect_left(ct,t),bisect_right(ot,t)-1
 if 0<i<len(cmd) and j>=0 and max(ct[i]-t,t-ct[i-1],t-ot[j])<=50_000_000:
  out.append([int(row['frame']),int(row['pts_90khz']),t,-odom[j][1],cmd[i-1][1],cmd[i][1],cmd[i][2]])
if not out:
 raise SystemExit("No aligned frame timestamps")
assert all(math.isfinite(v) for row in out for v in row)
with args.output.open('x', newline='') as f:
 w=csv.writer(f)
 w.writerow(['frame','pts_90khz','wall_time_ns','measured_speed_mps','previous_steering_rad','target_steering_rad','target_speed_mps'])
 w.writerows(out)
print(f"{len(out)}/{len(frames)} aligned frames",[(min(x[i] for x in out),max(x[i] for x in out)) for i in range(3,7)])
