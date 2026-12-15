import { useEffect, useRef } from 'react'

const sphereVertex = [
  '#version 300 es',
  'precision highp float;',
  'in vec3 aPosition; in vec3 aNormal;',
  'uniform mat4 uProjection; uniform mat4 uModelView;',
  'uniform float uTime; uniform float uReact;',
  'uniform vec2 uPointer; uniform vec2 uSquash;',
  'out vec3 vNormal; out vec3 vViewPosition; out vec3 vLocalPosition;',
  'float surfaceNoise(vec3 q) {',
  '  float slow=sin(q.x*3.1+uTime*.62)*sin(q.y*3.8-uTime*.47)*sin(q.z*3.4+uTime*.36);',
  '  float ripple=sin(q.x*8.0+uTime*1.35)*sin(q.y*6.0-uTime*1.1+q.z*2.0);',
  '  float fine=sin(q.x*16.0+uTime*1.7)*sin(q.y*13.0-uTime*1.4)*sin(q.z*15.0+uTime);',
  '  return slow*.009+ripple*.003+fine*.001;',
  '}',
  'void main() {',
  '  vec3 p = aPosition;',
  '  float textureWave=surfaceNoise(p);',
  '  float d = length(p.xy-uPointer);',
  '  float cursor = exp(-d*5.5)*uReact;',
  '  float displacement = textureWave + cursor*(.026+.008*sin(uTime*5.0-d*12.0));',
  '  vec3 tangent=normalize(cross(aNormal,abs(aNormal.y)<.92?vec3(0.0,1.0,0.0):vec3(1.0,0.0,0.0)));',
  '  vec3 bitangent=normalize(cross(aNormal,tangent));',
  '  float gradientT=(surfaceNoise(p+tangent*.012)-surfaceNoise(p-tangent*.012))/.024;',
  '  float gradientB=(surfaceNoise(p+bitangent*.012)-surfaceNoise(p-bitangent*.012))/.024;',
  '  vec3 perturbedNormal=normalize(aNormal-tangent*gradientT-bitangent*gradientB);',
  '  p += aNormal*displacement;',
  '  p.xy *= uSquash;',
  '  vec4 viewPosition = uModelView*vec4(p,1.0);',
  '  gl_Position = uProjection*viewPosition;',
  '  vNormal = mat3(uModelView)*perturbedNormal;',
  '  vViewPosition = viewPosition.xyz; vLocalPosition = p;',
  '}',
].join('\n')

const sphereFragment = [
  '#version 300 es',
  'precision highp float;',
  'in vec3 vNormal; in vec3 vViewPosition; in vec3 vLocalPosition;',
  'out vec4 outColor;',
  'void main() {',
  '  vec3 n=normalize(vNormal); vec3 v=normalize(-vViewPosition);',
  '  float diffuse=max(dot(n,normalize(vec3(-.44,.66,.62))),0.0);',
  '  vec3 r=reflect(-v,n);',
  '  float key=pow(max(dot(r,normalize(vec3(.48,.73,.52))),0.0),52.0);',
  '  float glint=pow(max(dot(r,normalize(vec3(.48,.73,.52))),0.0),118.0);',
  '  float broad=pow(max(dot(r,normalize(vec3(.32,.84,.42))),0.0),13.0);',
  '  float studio=pow(max(dot(r,normalize(vec3(-.68,.32,.67))),0.0),20.0);',
  '  float cyan=pow(max(dot(r,normalize(vec3(-.76,.3,.58))),0.0),28.0);',
  '  float top=pow(max(dot(r,normalize(vec3(-.22,.93,.3))),0.0),78.0);',
  '  float fresnel=pow(1.0-max(dot(n,v),0.0),3.15);',
  '  vec2 a=vec2((vLocalPosition.x+.36)*2.7,(vLocalPosition.y-.61)*4.7);',
  '  vec2 b=vec2((vLocalPosition.x-.62)*4.2,(vLocalPosition.y-.12)*2.3);',
  '  float softKey=exp(-dot(a,a));',
  '  float edgeKey=exp(-dot(b,b));',
  '  vec2 low=vec2((vLocalPosition.x+.06)*1.65,(vLocalPosition.y+.8)*2.9);',
  '  float lowerReflection=exp(-dot(low,low));',
  '  float horizonReflection=exp(-pow((vLocalPosition.y+.58)*5.0,2.0))*smoothstep(-.9,-.2,vLocalPosition.y);',
  '  float lowerRim=fresnel*(1.0-smoothstep(-.35,.2,vLocalPosition.y));',
  '  float reflectedHemisphere=(1.0-smoothstep(-.88,-.38,vLocalPosition.y))*fresnel;',
  '  float horizon=smoothstep(-.48,.72,r.y);',
  '  vec3 env=mix(vec3(.003,.005,.012),vec3(.055,.075,.105),horizon);',
  '  env+=vec3(.1,.14,.2)*pow(max(1.0-abs(r.y+.02),0.0),11.0);',
  '  vec3 color=mix(vec3(.002,.004,.009),vec3(.018,.028,.045),.2+diffuse*.42);',
  '  color=mix(color,env,.72);',
  '  color+=vec3(.58,.68,.82)*key*.72 + vec3(.23,.34,.48)*cyan*.22;',
  '  color+=vec3(.5,.56,.66)*broad*.48 + vec3(.43,.5,.6)*studio*.34 + vec3(.91,.96,1.0)*top*.52 + vec3(.66,.72,.8)*softKey*.42 + vec3(.42,.5,.61)*edgeKey*.26 + vec3(.25,.34,.48)*fresnel*.92 + vec3(.96,.985,1.0)*glint*.5;',
  '  color+=vec3(.56,.64,.75)*lowerReflection*.96 + vec3(.28,.36,.49)*reflectedHemisphere*.42 + vec3(.39,.47,.58)*horizonReflection*.52 + vec3(.78,.83,.91)*lowerRim*.58;',
  '  float soft=1.0-smoothstep(.28,.92,length(vLocalPosition.xy-vec2(-.34,.38)));',
  '  float grain=sin(vLocalPosition.x*34.0)*sin(vLocalPosition.y*29.0)*sin(vLocalPosition.z*31.0);',
  '  color+=vec3(.2,.27,.36)*soft*.18 + vec3(.04,.065,.1)*grain*.1;',
  '  outColor=vec4(color,.985);',
  '}',
].join('\n')

const ringVertex = [
  '#version 300 es',
  'precision highp float;',
  'in vec3 aPosition; uniform mat4 uProjection; uniform mat4 uModelView; uniform float uTime;',
  'out float vGlow; out float vGlint;',
  'void main(){ vec4 p=uModelView*vec4(aPosition,1.0); gl_Position=uProjection*p; float a=atan(aPosition.z,aPosition.x); vGlow=.07+.93*pow(abs(sin(a)),.62); vGlint=pow(max(cos(a+uTime*.32),0.0),18.0); }',
].join('\n')
const ringFragment = [
  '#version 300 es',
  'precision highp float;',
  'in float vGlow; in float vGlint; out vec4 outColor;',
  'void main(){ vec3 cyan=vec3(.38,.78,1.0); vec3 pearl=vec3(.88,.98,1.0); vec3 color=mix(cyan,pearl,vGlint*.88); outColor=vec4(color,.92*vGlow); }',
].join('\n')
const ringGlowFragment = [
  '#version 300 es',
  'precision highp float;',
  'in float vGlow; in float vGlint; out vec4 outColor;',
  'void main(){ vec3 color=mix(vec3(.12,.38,.75),vec3(.28,.72,1.0),vGlint); outColor=vec4(color,.22*vGlow); }',
].join('\n')

type Mesh = { buffer: WebGLBuffer; indexBuffer: WebGLBuffer; count: number }

function createProgram(gl: WebGL2RenderingContext, vertexSource: string, fragmentSource: string) {
  const compile = (type: number, source: string) => {
    const shader = gl.createShader(type)
    if (!shader) throw new Error('Could not create WebGL shader')
    gl.shaderSource(shader, source)
    gl.compileShader(shader)
    if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) {
      const message = gl.getShaderInfoLog(shader) ?? 'Shader compilation failed'
      gl.deleteShader(shader)
      throw new Error(message)
    }
    return shader
  }
  const vertex = compile(gl.VERTEX_SHADER, vertexSource)
  const fragment = compile(gl.FRAGMENT_SHADER, fragmentSource)
  const program = gl.createProgram()
  if (!program) throw new Error('Could not create WebGL program')
  gl.attachShader(program, vertex)
  gl.attachShader(program, fragment)
  gl.linkProgram(program)
  gl.deleteShader(vertex)
  gl.deleteShader(fragment)
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) {
    const message = gl.getProgramInfoLog(program) ?? 'Program linking failed'
    gl.deleteProgram(program)
    throw new Error(message)
  }
  return program
}

function createSphere(gl: WebGL2RenderingContext): Mesh {
  const rows = 56
  const columns = 84
  const vertices: number[] = []
  const indices: number[] = []
  for (let row = 0; row <= rows; row += 1) {
    const phi = row / rows * Math.PI
    for (let column = 0; column <= columns; column += 1) {
      const theta = column / columns * Math.PI * 2
      const x = -Math.cos(theta) * Math.sin(phi)
      const y = Math.cos(phi)
      const z = Math.sin(theta) * Math.sin(phi)
      vertices.push(x, y, z, x, y, z)
      if (row < rows && column < columns) {
        const a = row * (columns + 1) + column
        const b = a + columns + 1
        indices.push(a, b, a + 1, b, b + 1, a + 1)
      }
    }
  }
  const buffer = gl.createBuffer()
  const indexBuffer = gl.createBuffer()
  if (!buffer || !indexBuffer) throw new Error('Could not create sphere buffers')
  gl.bindBuffer(gl.ARRAY_BUFFER, buffer)
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(vertices), gl.STATIC_DRAW)
  gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, indexBuffer)
  gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint16Array(indices), gl.STATIC_DRAW)
  return { buffer, indexBuffer, count: indices.length }
}

function rotatePoint(x: number, y: number, z: number): [number, number, number] {
  const tilt = .55
  const roll = -.48
  const rx = x
  const ry = y * Math.cos(tilt) - z * Math.sin(tilt)
  const rz = y * Math.sin(tilt) + z * Math.cos(tilt)
  return [rx * Math.cos(roll) - ry * Math.sin(roll), rx * Math.sin(roll) + ry * Math.cos(roll), rz]
}

function createOrbit(gl: WebGL2RenderingContext, tubeRadius = .008): Mesh {
  const segments = 180
  const sides = 7
  const vertices: number[] = []
  const indices: number[] = []
  for (let i = 0; i <= segments; i += 1) {
    const angle = i / segments * Math.PI * 2
    for (let side = 0; side <= sides; side += 1) {
      const tube = side / sides * Math.PI * 2
      const radius = 1.75 + Math.cos(tube) * tubeRadius
      const point = rotatePoint(Math.cos(angle) * radius, Math.sin(tube) * tubeRadius, Math.sin(angle) * radius)
      vertices.push(...point)
      if (i < segments && side < sides) {
        const a = i * (sides + 1) + side
        const b = a + sides + 1
        indices.push(a, a + 1, b, b, a + 1, b + 1)
      }
    }
  }
  const buffer = gl.createBuffer()
  const indexBuffer = gl.createBuffer()
  if (!buffer || !indexBuffer) throw new Error('Could not create orbit buffers')
  gl.bindBuffer(gl.ARRAY_BUFFER, buffer)
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(vertices), gl.STATIC_DRAW)
  gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, indexBuffer)
  gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint16Array(indices), gl.STATIC_DRAW)
  return { buffer, indexBuffer, count: indices.length }
}

function perspective(fov: number, aspect: number) {
  const f = 1 / Math.tan(fov / 2)
  const near = .1
  const far = 40
  const range = 1 / (near - far)
  return new Float32Array([f/aspect,0,0,0, 0,f,0,0, 0,0,(near+far)*range,-1, 0,0,near*far*range*2,0])
}

function modelView(time: number) {
  const angle = time * .000075
  const tilt = Math.sin(time * .00032) * .025
  const c = Math.cos(angle)
  const s = Math.sin(angle)
  const ct = Math.cos(tilt)
  const st = Math.sin(tilt)
  return new Float32Array([c,st*s,-ct*s,0, 0,ct,st,0, s,-st*c,ct*c,0, 0,0,-6.7,1])
}

/** Real WebGL2 sphere mesh with shader deformation, reflective lighting and a depth-tested orbital tube. */
export function AmbientOrb() {
  const rootRef = useRef<HTMLDivElement>(null)
  const canvasRef = useRef<HTMLCanvasElement>(null)

  useEffect(() => {
    const root = rootRef.current
    const canvas = canvasRef.current
    const scene = root?.parentElement
    if (!root || !canvas || !scene) return
    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)')
    let gl: WebGL2RenderingContext | null = null
    let sphereProgram: WebGLProgram | undefined
    let ringProgram: WebGLProgram | undefined
    let ringGlowProgram: WebGLProgram | undefined
    let sphere: Mesh | undefined
    let orbit: Mesh | undefined
    let orbitGlow: Mesh | undefined
    let observer: ResizeObserver | undefined
    let frame = 0
    let visible = true
    let pointerX = 0
    let pointerY = 0
    let pointerActive = false
    let x = 0
    let y = 0
    let vx = 0
    let vy = 0
    let previousTime = 0
    let disposed = false

    try {
      gl = canvas.getContext('webgl2', { alpha: true, antialias: true, powerPreference: 'low-power' })
      if (!gl) throw new Error('WebGL2 is unavailable')
      sphereProgram = createProgram(gl, sphereVertex, sphereFragment)
      ringProgram = createProgram(gl, ringVertex, ringFragment)
      ringGlowProgram = createProgram(gl, ringVertex, ringGlowFragment)
      sphere = createSphere(gl)
      orbit = createOrbit(gl, .008)
      orbitGlow = createOrbit(gl, .03)
      gl.enable(gl.DEPTH_TEST)
      gl.depthFunc(gl.LEQUAL)
      gl.clearColor(0, 0, 0, 0)
    } catch {
      root.classList.add('ambient-orb--fallback')
      return () => root.classList.remove('ambient-orb--fallback')
    }

    const resize = () => {
      if (!gl) return
      const bounds = root.getBoundingClientRect()
      const ratio = Math.min(window.devicePixelRatio || 1, 1.65)
      const width = Math.max(1, Math.round(bounds.width * ratio))
      const height = Math.max(1, Math.round(bounds.height * ratio))
      if (canvas.width !== width || canvas.height !== height) {
        canvas.width = width
        canvas.height = height
        gl.viewport(0, 0, width, height)
      }
    }

    const onPointerMove = (event: PointerEvent) => { pointerX = event.clientX; pointerY = event.clientY; pointerActive = true }
    const onPointerLeave = () => { pointerActive = false }

    const render = (time: number) => {
      if (!gl || !sphereProgram || !ringProgram || !ringGlowProgram || !sphere || !orbit || !orbitGlow || disposed) return
      resize()
      const orbBounds = root.getBoundingClientRect()
      const step = previousTime ? Math.min((time - previousTime) / 16.67, 2) : 1
      previousTime = time
      const centerX = orbBounds.left + orbBounds.width * .5 - x
      const centerY = orbBounds.top + orbBounds.height * .5 - y
      const distance = pointerActive ? Math.hypot(pointerX - centerX - x, pointerY - centerY - y) : Number.POSITIVE_INFINITY
      const influence = Math.max(0, 1 - distance / 430)
      const targetX = (pointerActive ? Math.max(-34, Math.min(34, (pointerX - centerX) * .055 * influence)) : 0) + Math.sin(time * .00028) * 5
      const targetY = (pointerActive ? Math.max(-30, Math.min(30, (pointerY - centerY) * .05 * influence)) : 0) + Math.sin(time * .00042) * 8
      vx = (vx + (targetX - x) * .035 * step) * Math.pow(.84, step)
      vy = (vy + (targetY - y) * .035 * step) * Math.pow(.84, step)
      x += vx * step
      y += vy * step
      const speed = Math.min(Math.hypot(vx, vy) / 20, .025)
      const reaction = Math.max(0, 1 - distance / 245)
      root.style.transform = 'translate3d(calc(-50% + ' + x.toFixed(2) + 'px), calc(-50% + ' + y.toFixed(2) + 'px), 0) scale(' + (1 + speed + reaction * .008).toFixed(4) + ', ' + (1 - speed * .25 - reaction * .004).toFixed(4) + ')'
      const localX = pointerActive ? Math.max(-.9, Math.min(.9, (pointerX - centerX) / (orbBounds.width * .22))) : -1.4
      const localY = pointerActive ? Math.max(-.9, Math.min(.9, -(pointerY - centerY) / (orbBounds.height * .22))) : 1.4
      const projection = perspective(.66, canvas.width / Math.max(1, canvas.height))
      const view = modelView(time)
      gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT)

      gl.useProgram(sphereProgram)
      gl.bindBuffer(gl.ARRAY_BUFFER, sphere.buffer)
      gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, sphere.indexBuffer)
      const position = gl.getAttribLocation(sphereProgram, 'aPosition')
      const normal = gl.getAttribLocation(sphereProgram, 'aNormal')
      gl.enableVertexAttribArray(position)
      gl.vertexAttribPointer(position, 3, gl.FLOAT, false, 24, 0)
      gl.enableVertexAttribArray(normal)
      gl.vertexAttribPointer(normal, 3, gl.FLOAT, false, 24, 12)
      gl.uniformMatrix4fv(gl.getUniformLocation(sphereProgram, 'uProjection'), false, projection)
      gl.uniformMatrix4fv(gl.getUniformLocation(sphereProgram, 'uModelView'), false, view)
      gl.uniform1f(gl.getUniformLocation(sphereProgram, 'uTime'), time * .001)
      gl.uniform1f(gl.getUniformLocation(sphereProgram, 'uReact'), reaction)
      gl.uniform2f(gl.getUniformLocation(sphereProgram, 'uPointer'), localX, localY)
      gl.uniform2f(gl.getUniformLocation(sphereProgram, 'uSquash'), 1 + speed * .2 + reaction * .006, 1 - speed * .12 - reaction * .003)
      gl.drawElements(gl.TRIANGLES, sphere.count, gl.UNSIGNED_SHORT, 0)

      gl.enable(gl.BLEND)
      gl.blendFunc(gl.SRC_ALPHA, gl.ONE)
      gl.depthMask(false)
      const drawOrbit = (program: WebGLProgram, mesh: Mesh) => {
        gl!.useProgram(program)
        gl!.bindBuffer(gl!.ARRAY_BUFFER, mesh.buffer)
        gl!.bindBuffer(gl!.ELEMENT_ARRAY_BUFFER, mesh.indexBuffer)
        const position = gl!.getAttribLocation(program, 'aPosition')
        gl!.enableVertexAttribArray(position)
        gl!.vertexAttribPointer(position, 3, gl!.FLOAT, false, 12, 0)
        gl!.uniformMatrix4fv(gl!.getUniformLocation(program, 'uProjection'), false, projection)
        gl!.uniformMatrix4fv(gl!.getUniformLocation(program, 'uModelView'), false, view)
        gl!.uniform1f(gl!.getUniformLocation(program, 'uTime'), time * .001)
        gl!.drawElements(gl!.TRIANGLES, mesh.count, gl!.UNSIGNED_SHORT, 0)
      }
      drawOrbit(ringGlowProgram, orbitGlow)
      drawOrbit(ringProgram, orbit)
      gl.depthMask(true)
      gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA)
      if (!reducedMotion.matches && visible) frame = requestAnimationFrame(render)
    }

    const start = () => { cancelAnimationFrame(frame); previousTime = 0; render(performance.now()) }
    const onMotionChange = () => { if (reducedMotion.matches) cancelAnimationFrame(frame); else start() }
    observer = new ResizeObserver(resize)
    observer.observe(root)
    const visibility = new IntersectionObserver(([entry]) => { visible = entry?.isIntersecting ?? true; if (visible) start(); else cancelAnimationFrame(frame) }, { threshold: .02 })
    visibility.observe(root)
    window.addEventListener('pointermove', onPointerMove, { passive: true })
    window.addEventListener('pointerleave', onPointerLeave, { passive: true })
    reducedMotion.addEventListener('change', onMotionChange)
    resize()
    start()
    return () => {
      disposed = true
      cancelAnimationFrame(frame)
      observer?.disconnect()
      visibility.disconnect()
      window.removeEventListener('pointermove', onPointerMove)
      window.removeEventListener('pointerleave', onPointerLeave)
      reducedMotion.removeEventListener('change', onMotionChange)
      if (gl) {
        if (sphere) { gl.deleteBuffer(sphere.buffer); gl.deleteBuffer(sphere.indexBuffer) }
        if (orbit) { gl.deleteBuffer(orbit.buffer); gl.deleteBuffer(orbit.indexBuffer) }
        if (orbitGlow) { gl.deleteBuffer(orbitGlow.buffer); gl.deleteBuffer(orbitGlow.indexBuffer) }
        if (sphereProgram) gl.deleteProgram(sphereProgram)
        if (ringProgram) gl.deleteProgram(ringProgram)
        if (ringGlowProgram) gl.deleteProgram(ringGlowProgram)
      }
    }
  }, [])

  return (
    <div ref={rootRef} className="ambient-orb" aria-hidden="true">
      <canvas ref={canvasRef} className="ambient-orb__canvas" />
      <span className="ambient-orb__brand"><i /><i /></span>
    </div>
  )
}

