import http.client
import time
import statistics
from record import save


def check(tool, version, scope, path='/', marker=b'Index article', port=4173):
    conn = http.client.HTTPConnection('127.0.0.1', port, timeout=10)
    rows=[]
    try:
        for n in range(6):
            timings=[]
            for _ in range(100):
                start=time.perf_counter()
                conn.request('GET',path)
                response=conn.getresponse()
                body=response.read()
                elapsed=1000*(time.perf_counter()-start)
                if response.status != 200 or marker not in body:
                    raise ValueError((response.status,body[:150]))
                timings.append(elapsed)
            if n:
                rows.append(dict(request_p95_ms=sorted(timings)[94],request_median_ms=statistics.median(timings),
                                 body_kib=len(body)/1024))
    finally:
        conn.close()
    save('server','http-page',tool,version,
         scope+' Sequential loopback GET, 100 warmups and 5 batches of 100. Status and response marker checked every time. Includes client cost. No concurrency or saturation test.',
         rows, path=path, verified=600)
