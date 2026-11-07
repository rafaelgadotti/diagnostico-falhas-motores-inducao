import { useEffect, useRef } from "react"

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

// Fase e velocidade de deriva de cada ponto (fixas, para o desenho ser sempre o mesmo).
const deriva = nodes.map(() => ({ fase: aleatorio() * Math.PI * 2, vel: 0.15 + aleatorio() * 0.25 }))

const opacidadeBase = (d: number) => Math.max(0, 1 - d / MAX_DIST) * 0.35

// Interação com o mouse (unidades do viewBox 800x800).
const RAIO_MOUSE = 170 // até onde o cursor atrai e acende
const ATRACAO = 0.045 // força de atração em direção ao cursor
const MOLA = 0.02 // força que traz o ponto de volta para casa
const AMORTECIMENTO = 0.86
const AMPLITUDE_DERIVA = 7

interface NeuralNetworkPatternProps {
  className?: string
}

/**
 * Rede de pontos do fundo do login. Os pontos derivam devagar; perto do cursor são puxados de
 * leve e as ligações acendem. O SVG não recebe eventos (pointer-events-none): o movimento do mouse
 * é lido no elemento pai. Com "reduzir movimento" ativado no sistema, a rede fica parada.
 */
export function NeuralNetworkPattern({ className }: NeuralNetworkPatternProps) {
  const svgRef = useRef<SVGSVGElement>(null)

  useEffect(() => {
    const svg = svgRef.current
    const area = svg?.parentElement
    if (!svg || !area) return
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return

    const linhas = Array.from(svg.querySelectorAll<SVGLineElement>("line"))
    const circulos = Array.from(svg.querySelectorAll<SVGCircleElement>("circle"))
    const pos = nodes.map((n) => ({ x: n.x, y: n.y, vx: 0, vy: 0 }))
    let mouse: { x: number; y: number } | null = null
    let quadro = 0

    function aoMover(ev: PointerEvent) {
      const matriz = svg!.getScreenCTM()
      if (!matriz) return
      const p = new DOMPoint(ev.clientX, ev.clientY).matrixTransform(matriz.inverse())
      mouse = { x: p.x, y: p.y }
    }
    function aoSair() {
      mouse = null
    }

    function passo(t: number) {
      const s = t / 1000
      for (let i = 0; i < nodes.length; i++) {
        const n = nodes[i]
        const p = pos[i]
        const { fase, vel } = deriva[i]
        // "Casa" do ponto, com uma deriva lenta em volta da posição original.
        const cx = n.x + Math.cos(s * vel + fase) * AMPLITUDE_DERIVA
        const cy = n.y + Math.sin(s * vel * 1.3 + fase) * AMPLITUDE_DERIVA
        p.vx += (cx - p.x) * MOLA
        p.vy += (cy - p.y) * MOLA
        if (mouse) {
          const dx = mouse.x - p.x
          const dy = mouse.y - p.y
          const d = Math.hypot(dx, dy)
          if (d < RAIO_MOUSE && d > 1) {
            const f = (1 - d / RAIO_MOUSE) * ATRACAO
            p.vx += dx * f
            p.vy += dy * f
          }
        }
        p.vx *= AMORTECIMENTO
        p.vy *= AMORTECIMENTO
        p.x += p.vx
        p.y += p.vy

        const brilho = mouse ? Math.max(0, 1 - Math.hypot(mouse.x - p.x, mouse.y - p.y) / RAIO_MOUSE) : 0
        const c = circulos[i]
        c.setAttribute("cx", p.x.toFixed(1))
        c.setAttribute("cy", p.y.toFixed(1))
        c.setAttribute("r", (n.r * (1 + brilho * 0.8)).toFixed(2))
        c.setAttribute("opacity", (0.55 + brilho * 0.45).toFixed(2))
      }
      for (let k = 0; k < edges.length; k++) {
        const { a, b, d } = edges[k]
        const pa = pos[a]
        const pb = pos[b]
        let brilho = 0
        if (mouse) {
          const mx = (pa.x + pb.x) / 2 - mouse.x
          const my = (pa.y + pb.y) / 2 - mouse.y
          brilho = Math.max(0, 1 - Math.hypot(mx, my) / RAIO_MOUSE)
        }
        const l = linhas[k]
        l.setAttribute("x1", pa.x.toFixed(1))
        l.setAttribute("y1", pa.y.toFixed(1))
        l.setAttribute("x2", pb.x.toFixed(1))
        l.setAttribute("y2", pb.y.toFixed(1))
        l.setAttribute("opacity", Math.min(0.9, opacidadeBase(d) + brilho * 0.6).toFixed(3))
      }
      quadro = requestAnimationFrame(passo)
    }

    area.addEventListener("pointermove", aoMover)
    area.addEventListener("pointerleave", aoSair)
    quadro = requestAnimationFrame(passo)
    return () => {
      cancelAnimationFrame(quadro)
      area.removeEventListener("pointermove", aoMover)
      area.removeEventListener("pointerleave", aoSair)
    }
  }, [])

  return (
    <svg
      ref={svgRef}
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
            opacity={opacidadeBase(d)}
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
