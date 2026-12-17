"""Generate the repeated-three-color arms stress case; expected answer 233226140."""
N = 50000
L = 400
edges = []
for v in range(1, N):
    u = 0 if v % L == 1 else v - 1
    edges.append((u+1, v+1, 1+v%3))
print(N)
for edge in sorted(edges):
    print(*edge)
