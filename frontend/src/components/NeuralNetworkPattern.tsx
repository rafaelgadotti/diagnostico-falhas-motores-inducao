const WIDTH = 800
const HEIGHT = 800
const NODE_COUNT = 55
const MAX_DIST = 130
const EDGES_PER_NODE = 3

function pseudoAleatorio(seed: number) {
  let estado = seed
  return () => {
    estado = (estado * 16807) % 2147483647
    return (estado - 1) / 2147483646
  }
}

const aleatorio = pseudoAleatorio(42)

const nodes = Array.from({ length: NODE_COUNT }, (_, i) => ({
  id: i,
  x: aleatorio() * WIDTH,
  y: aleatorio() * HEIGHT,
  r: 1.2 + aleatorio() * 1.8,
}))

const edges: { a: number; b: number; d: number }[] = []
for (let i = 0; i < nodes.length; i++) {
  const vizinhos: { j: number; d: number }[] = []
  for (let j = 0; j < nodes.length; j++) {
    if (i === j) continue
    const dx = nodes[i].x - nodes[j].x
    const dy = nodes[i].y - nodes[j].y
    const d = Math.sqrt(dx * dx + dy * dy)
    if (d < MAX_DIST) vizinhos.push({ j, d })
  }
  vizinhos.sort((a, b) => a.d - b.d)
  for (const { j, d } of vizinhos.slice(0, EDGES_PER_NODE)) {
    if (i < j) edges.push({ a: i, b: j, d })
  }
}

interface NeuralNetworkPatternProps {
  className?: string
}

export function NeuralNetworkPattern({ className }: NeuralNetworkPatternProps) {
  return (
    <svg
      className={className}
      viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
      preserveAspectRatio="xMidYMid slice"
      aria-hidden="true"
    >
      <g stroke="#00967f" strokeWidth={1}>
        {edges.map(({ a, b, d }) => (
          <line
            key={`${a}-${b}`}
            x1={nodes[a].x}
            y1={nodes[a].y}
            x2={nodes[b].x}
            y2={nodes[b].y}
            opacity={Math.max(0, 1 - d / MAX_DIST) * 0.35}
          />
        ))}
      </g>
      <g fill="#5eead4">
        {nodes.map((n) => (
          <circle key={n.id} cx={n.x} cy={n.y} r={n.r} opacity={0.55} />
        ))}
      </g>
    </svg>
  )
}
