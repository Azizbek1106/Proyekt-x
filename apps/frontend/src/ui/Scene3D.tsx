import { Canvas, useFrame, useThree } from '@react-three/fiber'
import { useMemo, useRef } from 'react'
import * as THREE from 'three'

const STATUS_COLORS: Record<string, [string, string]> = {
  running: ['#8b5cf6', '#22d3ee'],
  warming_up: ['#8b5cf6', '#a78bfa'],
  paused: ['#f59e0b', '#fbbf24'],
  killed: ['#ef5350', '#b71c1c'],
  stopped: ['#64748b', '#94a3b8'],
  error: ['#ef5350', '#f97316'],
}

// Liquid-glass bubble: fresnel rim glow + soft inner gradient, organic wobble in the vertex shader.
const vertex = /* glsl */ `
  uniform float uTime;
  uniform float uSpeed;
  varying vec3 vNormal;
  varying vec3 vView;
  varying float vY;
  void main() {
    vec3 p = position;
    float n = sin(p.x * 2.1 + uTime * uSpeed) * cos(p.y * 2.3 + uTime * 0.8 * uSpeed) * sin(p.z * 1.9 + uTime * 0.6);
    p += normal * n * 0.08;
    vec4 mv = modelViewMatrix * vec4(p, 1.0);
    vNormal = normalize(normalMatrix * normal);
    vView = normalize(-mv.xyz);
    vY = normal.y;
    gl_Position = projectionMatrix * mv;
  }
`
const fragment = /* glsl */ `
  uniform vec3 uA;
  uniform vec3 uB;
  uniform float uAlpha;
  varying vec3 vNormal;
  varying vec3 vView;
  varying float vY;
  void main() {
    float fres = pow(1.0 - max(dot(vNormal, vView), 0.0), 2.6);
    vec3 col = mix(uA, uB, smoothstep(-0.8, 0.9, vY));
    // specular-ish highlight towards the top-left, like light on glass
    float spec = pow(max(dot(reflect(-vView, vNormal), normalize(vec3(-0.4, 0.8, 0.6))), 0.0), 24.0);
    float a = (fres * 0.85 + 0.035 + spec * 0.5) * uAlpha;
    gl_FragColor = vec4(col + spec * 0.6, a);
  }
`

function Orb({ status, light }: { status: string; light: boolean }) {
  const mesh = useRef<THREE.Mesh>(null)
  const { viewport, pointer } = useThree()
  const [a, b] = STATUS_COLORS[status] ?? STATUS_COLORS.stopped
  const uniforms = useMemo(
    () => ({
      uTime: { value: 0 },
      uSpeed: { value: 1 },
      uA: { value: new THREE.Color(a) },
      uB: { value: new THREE.Color(b) },
      uAlpha: { value: light ? 0.55 : 0.75 },
    }),
    [],
  )
  const targetA = useMemo(() => new THREE.Color(a), [a])
  const targetB = useMemo(() => new THREE.Color(b), [b])

  useFrame((state, dt) => {
    const m = mesh.current
    if (!m) return
    uniforms.uTime.value = state.clock.elapsedTime
    uniforms.uSpeed.value = THREE.MathUtils.lerp(uniforms.uSpeed.value, status === 'running' ? 1 : status === 'killed' ? 2.4 : 0.45, 0.02)
    uniforms.uA.value.lerp(targetA, 0.03)
    uniforms.uB.value.lerp(targetB, 0.03)
    uniforms.uAlpha.value = light ? 0.55 : 0.75
    m.rotation.y += dt * 0.15
    m.rotation.x = THREE.MathUtils.lerp(m.rotation.x, pointer.y * 0.3, 0.04)
    // parked in the upper-right corner, drifts slightly with the pointer
    m.position.x = THREE.MathUtils.lerp(m.position.x, viewport.width * 0.36 + pointer.x * 0.2, 0.04)
    m.position.y = THREE.MathUtils.lerp(m.position.y, viewport.height * 0.3 + pointer.y * 0.12, 0.04)
  })

  return (
    <mesh ref={mesh} scale={0.95}>
      <icosahedronGeometry args={[1, 32]} />
      <shaderMaterial vertexShader={vertex} fragmentShader={fragment} uniforms={uniforms} transparent depthWrite={false} blending={light ? THREE.NormalBlending : THREE.AdditiveBlending} />
    </mesh>
  )
}

function Particles({ count = 1400, light }: { count?: number; light: boolean }) {
  const ref = useRef<THREE.Points>(null)
  const { positions, colors } = useMemo(() => {
    const positions = new Float32Array(count * 3)
    const colors = new Float32Array(count * 3)
    const c1 = new THREE.Color('#8b5cf6')
    const c2 = new THREE.Color('#22d3ee')
    const tmp = new THREE.Color()
    for (let i = 0; i < count; i++) {
      const r = 4 + Math.random() * 9
      const th = Math.random() * Math.PI * 2
      const ph = Math.acos(2 * Math.random() - 1)
      positions[i * 3] = r * Math.sin(ph) * Math.cos(th)
      positions[i * 3 + 1] = r * Math.sin(ph) * Math.sin(th) * 0.6
      positions[i * 3 + 2] = r * Math.cos(ph) - 4
      tmp.copy(c1).lerp(c2, Math.random())
      colors.set([tmp.r, tmp.g, tmp.b], i * 3)
    }
    return { positions, colors }
  }, [count])

  const dot = useMemo(() => {
    // round, soft particles instead of the default squares
    const c = document.createElement('canvas')
    c.width = c.height = 64
    const g = c.getContext('2d')!
    const grad = g.createRadialGradient(32, 32, 0, 32, 32, 32)
    grad.addColorStop(0, 'rgba(255,255,255,1)')
    grad.addColorStop(0.35, 'rgba(255,255,255,0.8)')
    grad.addColorStop(1, 'rgba(255,255,255,0)')
    g.fillStyle = grad
    g.fillRect(0, 0, 64, 64)
    return new THREE.CanvasTexture(c)
  }, [])

  useFrame((state, dt) => {
    if (!ref.current) return
    ref.current.rotation.y += dt * 0.012
    ref.current.rotation.x = THREE.MathUtils.lerp(ref.current.rotation.x, state.pointer.y * 0.06, 0.02)
  })

  return (
    <points ref={ref}>
      <bufferGeometry>
        <bufferAttribute attach="attributes-position" args={[positions, 3]} />
        <bufferAttribute attach="attributes-color" args={[colors, 3]} />
      </bufferGeometry>
      <pointsMaterial size={0.06} map={dot} vertexColors transparent opacity={light ? 0.4 : 0.7} sizeAttenuation depthWrite={false} />
    </points>
  )
}

export default function Scene3D({ status, light }: { status: string; light: boolean }) {
  return (
    <div className="pointer-events-none fixed inset-0 z-0" aria-hidden>
      <Canvas
        dpr={[1, 1.5]}
        camera={{ position: [0, 0, 6], fov: 45 }}
        gl={{ antialias: true, alpha: true, powerPreference: 'low-power' }}
        eventSource={document.body}
        eventPrefix="client"
      >
        <Orb status={status} light={light} />
        <Particles light={light} />
      </Canvas>
    </div>
  )
}
