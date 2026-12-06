import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { RGBELoader } from 'three/addons/loaders/RGBELoader.js';
import { KTX2Loader } from 'three/addons/loaders/KTX2Loader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';

const $ = (id) => document.getElementById(id);
const viewport = $('viewport');
const icon = (button, name) => button.querySelector('use').setAttribute('href', '#ico-' + name);
const flag = (button, enabled) => button.setAttribute('aria-pressed', String(enabled));
const modes = [...document.querySelectorAll('[data-mode]')];
const moving = new Set(['plate','gear','arbor','barrel','spring','escape','winding','balance','hair','fork','bridge','screw','jewel','rotor','mass','bearing']);
const descriptions = {
  case: 'Protege el calibre y sostiene el cristal, el fondo y los extremos del brazalete.',
  bezel: 'Asienta el zafiro frontal sobre su junta y protege el canto del cristal.',
  crystal: 'El zafiro permite inspeccionar el interior. El tratamiento antirreflejos reduce el velo sobre la superficie.',
  seal: 'Se comprime entre dos superficies para sellar la unión.',
  rehaut: 'El anillo entre esfera y bisel lleva la escala de minutos.',
  dial: 'Los surcos radiales del acabado satinado cambian de brillo con el ángulo de la luz.',
  index: 'Marcador individual con flancos pulidos e inserto luminiscente.',
  hand: 'El tren de indicación transmite el giro a las agujas mediante ejes concéntricos.',
  back: 'El anillo roscado del fondo sujeta el zafiro que deja ver el calibre.',
  crown: 'Acciona el remontuar. El estriado aporta agarre para dar cuerda y ajustar la hora.',
  link: 'Eslabón facetado del brazalete. Articula sobre un pasador transversal.',
  pin: 'Eje transversal que une dos eslabones y permite que el brazalete flexione.',
  clasp: 'Las hojas articuladas se pliegan bajo la cubierta del cierre.',
  plate: 'Soporte que fija las posiciones de los ejes y mantiene la alineación del calibre.',
  gear: 'Los dientes transmiten el par de una etapa a la siguiente. El piñón comparte eje con su rueda.',
  arbor: 'Eje de giro rectificado. Sus pivotes se apoyan en cojinetes de rubí.',
  barrel: 'Contiene el muelle real y entrega su energía al tren de ruedas.',
  spring: 'Almacena energía al enrollarse y entrega par a medida que se distiende.',
  escape: 'Sus dientes liberan el tren por pasos y transmiten impulsos al oscilador.',
  winding: 'Conduce el giro de la corona al sistema de carga o al de puesta en hora.',
  balance: 'Su inercia y la elasticidad de la espiral regulan el intervalo entre impulsos.',
  hair: 'Vuelve el volante hacia su posición de reposo en cada oscilación.',
  fork: 'Las paletas enganchan y liberan los dientes de escape de forma alterna.',
  bridge: 'Sostiene los pivotes desde el fondo y fija la altura de las ruedas.',
  screw: 'Fija el puente a la platina. La ranura permite ajustar el par de apriete.',
  jewel: 'El orificio del rubí guía un pivote y ofrece una superficie de baja fricción.',
  rotor: 'Su masa excéntrica gira con el movimiento de la muñeca para cargar el muelle real.',
  mass: 'El tungsteno concentra peso cerca del perímetro y aumenta el momento del rotor.',
  bearing: 'Las bolas ruedan entre dos pistas para soportar el rotor con poca fricción.',
};
const captions = {
  assembled: 'Reloj mecánico automático',
  exploded: 'Arquitectura del ensamblaje',
  movement: 'Movimiento automático M01',
  macro: 'Acabados y mecanizado',
};

const hero = new THREE.Vector3(.57,1.10,-.23).normalize();
const rear = new THREE.Vector3(-.25,-1,.21).normalize();
const explodedView = new THREE.Vector3(.84,.52,-.30).normalize();
const cameraPresets = {
  hero, rear,
  front:new THREE.Vector3(.0001,1,0),
  side:new THREE.Vector3(1,.035,-.09).normalize(),
};
const defaultTarget = new THREE.Vector3(0,-.98,0);
const upAxis = new THREE.Vector3(.34,0,-.940).normalize();
const rotationAxis = new THREE.Vector3(0,1,0);
const projected = new THREE.Vector2();
const raycaster = new THREE.Raycaster();
const scene = new THREE.Scene();
const watch = new THREE.Group();
const batches = new THREE.Group();
scene.add(watch,batches);
const camera = new THREE.PerspectiveCamera(36,1,.04,110);
camera.up.copy(upAxis);
const positions = [];
const pickables = [];
const batchMaterials = new Map();
const explosionUniform = {value:0};
const axialUniform = {value:0};
let renderer, controls, glass, ktx;
let mode = 'assembled';
let selected = null, isolated = null;
let running = !matchMedia('(prefers-reduced-motion: reduce)').matches;
let rotate = false, focus, frame = 0, last = 0, loaded = false;
let amount = 0, desiredAmount = 0, quality = 'auto', level = 1;
let timer = 0, rotorAngle = .41, rotorSpeed = 0, rotorTarget = .41, lastView = 0;
let wristTime = Date.now(), inputStart, lastProfile = 0;
let samples = [], average = 0, renderedFrames = 0;
let useBatches = false;
let intersections = [];

function fail(message) {
  $('loading').hidden = false;
  $('loading').classList.add('failed');
  $('loading').querySelector('p').textContent = message;
  $('retry').hidden = false;
  $('status-text').textContent = 'Visor no disponible';
}
$('retry').addEventListener('click', () => location.reload());

function changeStatus() {
  $('status').classList.toggle('paused', !running);
  $('status-text').textContent = !loaded ? 'Cargando calibre' : running ? 'Calibre en marcha' : 'Calibre en pausa';
  const label = running ? 'Pausar el movimiento' : 'Reanudar el movimiento';
  $('run').setAttribute('aria-label', label);
  $('run').title = label;
  flag($('run'), !running);
  icon($('run'), running ? 'pause' : 'play');
}

function dimensions() {
  const box = viewport.getBoundingClientRect();
  const narrow = matchMedia('(max-width: 700px), (max-width: 1050px) and (orientation: portrait)').matches;
  const x = narrow ? 0 : -box.width * (mode === 'assembled' ? .096 : .066);
  const y = narrow ? -box.height * (mode === 'assembled' ? .095 : .072) : mode === 'exploded' ? box.height*.045 : -box.height*.029;
  camera.setViewOffset(box.width,box.height,x,y,box.width,box.height);
  renderer.setSize(box.width,box.height,false);
  return narrow;
}

function schedule() {
  if (!frame && !document.hidden && loaded) frame = requestAnimationFrame(render);
}

function applyQuality(next) {
  level = next;
  const limits = [1,1.45,2];
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, limits[level]));
  scene.environmentIntensity = .66;
  if (glass) glass.envMapIntensity = level === 0 ? .8 : 1;
  dimensions();
  visibility();
  schedule();
}

function setView(direction, distance, center = defaultTarget, instant = false) {
  const from = camera.position.clone().sub(controls.target).normalize();
  const to = direction.clone().normalize();
  const axis = new THREE.Vector3().crossVectors(from,to);
  if (axis.lengthSq() < 1e-8) axis.copy(upAxis);
  axis.normalize();
  const arc = Math.acos(THREE.MathUtils.clamp(from.dot(to),-1,1));
  if (instant) {
    controls.target.copy(center);
    camera.position.copy(center).addScaledVector(to,distance);
    controls.update();
    focus = null;
  } else {
    focus = {
      start:performance.now(),
      from, to, axis, arc, distance, center:center.clone(),
      length:camera.position.distanceTo(controls.target),
      target:controls.target.clone(),
    };
  }
  schedule();
}

function updateCamera(now, dt) {
  if (!focus) return controls.update(dt);
  const lambda = Math.min(1,(now-focus.start)/635);
  const t = lambda < .5 ? 4*lambda**3 : 1-(-2*lambda+2)**3/2;
  controls.target.lerpVectors(focus.target,focus.center,t);
  const dir = lambda === 1 ? focus.to : focus.from.clone().applyAxisAngle(focus.axis,focus.arc*t);
  camera.position.copy(controls.target).addScaledVector(dir,THREE.MathUtils.lerp(focus.length,focus.distance,t));
  controls.update(dt);
  if (lambda === 1) focus = null;
  return true;
}

function smartBounds(part) {
  const box = new THREE.Box3().setFromObject(part.root,true);
  return {center:box.getCenter(new THREE.Vector3()),radius:box.getSize(new THREE.Vector3()).length()/2};
}

function aimPart(part, close = false) {
  const {center,radius} = smartBounds(part);
  let direction = camera.position.clone().sub(controls.target).normalize();
  if (close) direction = part.data.part === 'crown' ? new THREE.Vector3(1,.63,.24) :
    moving.has(part.data.part) ? rear : hero;
  const distance = close ? Math.max(.81,radius*3.35) :
    Math.max(radius*4.8,Math.min(camera.position.distanceTo(controls.target)*.79,mode === 'exploded' ? 13.5 : 6.8));
  setView(direction,distance,center);
}

function setSelection(part, focusPiece = true) {
  selected = part;
  $('part-list').value = part ? String(positions.indexOf(part)) : '';
  isolated = null;
  $('selection').hidden = !part;
  $('spec').hidden = Boolean(part) || mode !== 'assembled';
  $('isolate').textContent = 'Aislar pieza';
  flag($('isolate'),false);
  if (part) {
    $('part-name').textContent = part.data.label;
    $('part-detail').textContent = descriptions[part.data.part];
    if (focusPiece) aimPart(part);
  }
  visibility();
  schedule();
}

function chooseMacro(name) {
  for (const part of positions) if (part.data.part === name) {
    const isInternal = moving.has(name);
    viewport.dataset.internal = String(isInternal);
    setSelection(part,false);
    visibility();
    if (name === 'dial') {
      setView(hero,5.25,new THREE.Vector3(0,.29,-.23));
    } else {
      aimPart(part,true);
    }
    return;
  }
}

function separation(value, instant = false) {
  desiredAmount = Number(value)/100;
  if (instant) {
    amount = desiredAmount;
    updatePieces(0,true);
  }
  $('explode').value = value;
  $('percentage').value = Math.round(value) + ' %';
  schedule();
}

function showMode(next, instant = false) {
  if (!loaded) return;
  mode = next;
  document.body.dataset.mode = mode;
  for (const button of modes) flag(button,button.dataset.mode === mode);
  viewport.dataset.internal = 'false';
  $('intro-caption').textContent = captions[mode];
  $('explode-control').hidden = mode !== 'exploded';
  $('macro-control').hidden = mode !== 'macro';
  const mobile = dimensions();
  separation(mode === 'exploded' ? 100 : 0,instant || mode !== 'exploded');
  setSelection(null);
  if (mode === 'assembled') setView(hero,mobile ? 18.1 : 15.1,defaultTarget,instant);
  if (mode === 'exploded') setView(explodedView,mobile ? 25 : 22.05,new THREE.Vector3(0,-.55,0));
  if (mode === 'movement') setView(rear,mobile ? 8.65 : 7.38,new THREE.Vector3(0,-.29,0));
  if (mode === 'macro') chooseMacro($('macro-part').value);
}

function internalPart(part) {
  const {part:kind,layer} = part.data;
  return moving.has(kind) && !(kind === 'screw' && layer < -3);
}

function showInternalOnly() {
  return mode === 'movement' || mode === 'macro' && viewport.dataset.internal === 'true';
}

function visiblePart(part) {
  if (isolated) return part === isolated;
  if (part.data.detail && level===0 && selected!==part && mode!=='exploded') return false;
  return !showInternalOnly() || internalPart(part);
}

function visibility() {
  useBatches = !isolated;
  batches.visible = useBatches;
  for (const part of positions) {
    part.available = visiblePart(part);
    const detailVisible = !part.data.detail || level > 0 || mode==='exploded';
    part.root.visible = part.available && !(part.batched && useBatches && detailVisible);
  }
  for (const batch of batches.children) {
    const hasDetail = !batch.userData.detail || level > 0 || mode==='exploded';
    batch.visible = hasDetail && (!showInternalOnly() || batch.userData.internal);
  }
}

function updatePieces(dt,force = false) {
  const changed = Math.abs(amount-desiredAmount) > .0001;
  if (changed) {
    amount = THREE.MathUtils.damp(amount,desiredAmount,9.5,dt);
    if (Math.abs(amount-desiredAmount)<.0008) amount = desiredAmount;
  }
  if (changed || force) {
    const axial = amount * (1.19 + .125*amount);
    explosionUniform.value = amount;
    axialUniform.value = axial;
    const bearingInstance = batches.getObjectByName('Bearing balls');
    if (bearingInstance) bearingInstance.position.y = -3.12*axial;
    for (const part of positions) {
      const {layer,side,part:kind} = part.data;
      const isCrown = kind === 'crown' || kind==='winding';
      part.root.position.copy(part.origin);
      part.root.position.y += layer*axial;
      if (side && isCrown) part.root.position.x += side*amount;
      else if (side) part.root.position.z -= side*amount;
    }
  }
  if (!running && !force) return changed;
  if (running) {
    wristTime = Date.now();
    const view = Math.atan2(camera.position.x-controls.target.x,camera.position.y-controls.target.y);
    const diff = Math.atan2(Math.sin(view-lastView),Math.cos(view-lastView));
    lastView = view;
    rotorTarget -= diff*.85;
    rotorSpeed += (rotorTarget+.27*Math.sin(timer*.88)-rotorAngle)*dt*7;
    rotorSpeed *= Math.exp(-dt*2.35);
    rotorAngle += rotorSpeed*dt;
  }
  const time = new Date(wristTime);
  const sec = time.getSeconds() + Math.floor(time.getMilliseconds()/125)/8;
  const minutes = time.getMinutes()+sec/60;
  const hours = time.getHours()%12+minutes/60;
  const period = timer*4*Math.PI*2;
  const fourth = -timer*Math.PI/30;
  const third = -fourth*(12/51);
  const center = -third*(12/68);
  const barrel = -center*(12/74);
  const angles = {
    seconds:-sec*Math.PI/30, minutes:-minutes*Math.PI/30, hours:-hours*Math.PI/6,
    balance:Math.sin(period)*1.47, hair:Math.sin(period)*.058,
    fork:Math.sin(period) >= 0 ? .16 : -.16, rotor:rotorAngle,
    barrel, center, third, fourth, escape:Math.floor(timer*8)*Math.PI/20,
    reverser:rotorAngle*2.12, winding:-rotorAngle*1.94,
    motionMinute:-minutes*Math.PI/30, motionHour:-hours*Math.PI/6,
  };
  for (const part of positions) if (part.data.motion) {
    part.root.quaternion.setFromAxisAngle(rotationAxis,angles[part.data.motion] || 0);
  }
  return changed;
}

function profile(now, delta) {
  if (!delta || delta > .95) return;
  samples.push(delta);
  if (samples.length > 240) samples.shift();
  if (now-lastProfile < 3200 || samples.length<14) return;
  lastProfile = now;
  const mean = samples.reduce((a,b)=>a+b)/samples.length;
  average = 1/mean;
  if (quality === 'auto' && average < 39 && level > 0) applyQuality(level-1);
  else if (quality === 'auto' && average > 55 && level < 1) applyQuality(level+1);
  samples = [];
}

function render(now) {
  frame = 0;
  if (document.hidden || !loaded) return;
  const rawDelta = last ? (now-last)/1000 : 0;
  const dt = Math.min(.16,rawDelta);
  last = now;
  profile(now,rawDelta);
  const animatingCamera = updateCamera(now,dt);
  if (running) timer += rawDelta;
  const movingParts = updatePieces(dt);
  renderer.render(scene,camera);
  renderedFrames++;
  if (running || rotate || animatingCamera || movingParts) schedule();
  else last = 0;
}

function partAt(event) {
  const r = viewport.getBoundingClientRect();
  projected.set(2*(event.clientX-r.left)/r.width-1,1-2*(event.clientY-r.top)/r.height);
  raycaster.setFromCamera(projected,camera);
  intersections.length = 0;
  scene.updateMatrixWorld(true);
  raycaster.intersectObjects(pickables,false,intersections);
  return intersections.map((hit) => hit.object.userData.item)
    .find((pick) => pick.available && (pick.data.part !== 'crystal' || mode === 'exploded' && amount > .31));
}

function prepareGlass(material) {
  // At grazing angles a coated sapphire surface reflects more than at normal incidence.
  glass = new THREE.MeshPhysicalMaterial({
    color:0xb8ccdf, transparent:true, opacity:.68, depthWrite:false,
    roughness:.125, metalness:.02, ior:1.76, side:THREE.FrontSide,
    envMapIntensity:1, clearcoat:.37,
  });
  glass.name = material.name;
  glass.onBeforeCompile = (shader) => {
    shader.fragmentShader = shader.fragmentShader.replace('#include <normal_fragment_maps>',
      '#include <normal_fragment_maps>\n float rim = pow(1.0 - clamp(abs(dot(normal, normalize(vViewPosition))),0.0,1.0), 4.5);\n diffuseColor.a *= mix(0.018, 0.67, rim);');
  };
  return glass;
}

function batchedMaterial(original) {
  if (batchMaterials.has(original)) return batchMaterials.get(original);
  const material = original.clone();
  material.onBeforeCompile = (shader) => {
    shader.uniforms.explosion = explosionUniform;
    shader.uniforms.axialExplosion = axialUniform;
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>','#include <common>\nattribute vec3 partOffset;\nuniform float explosion;\nuniform float axialExplosion;')
      .replace('#include <begin_vertex>','#include <begin_vertex>\ntransformed += partOffset * vec3(explosion, axialExplosion, explosion);');
  };
  batchMaterials.set(original,material);
  return material;
}

function batchStatic() {
  const groups = new Map();
  watch.updateMatrixWorld(true);
  for (const part of positions) {
    if (part.data.motion || part.data.part==='crystal' || part.data.part==='bearing') continue;
    const internal = internalPart(part);
    const detail = Boolean(part.data.detail);
    const {layer,side,part:kind} = part.data;
    const isCrown = kind==='crown' || kind==='winding';
    part.root.traverse((object) => {
      if (!object.isMesh) return;
      const source = object.geometry;
      if (!source.attributes.position || !source.attributes.normal) return;
      const geometry = new THREE.BufferGeometry();
      for (const key of ['position','normal','uv']) {
        const attr = source.attributes[key];
        if (!attr) continue;
        const values = new Float32Array(attr.count*attr.itemSize);
        for (let i=0;i<attr.count;i++) {
          for (let c=0;c<attr.itemSize;c++) values[i*attr.itemSize+c] = attr.getComponent(i,c);
        }
        geometry.setAttribute(key,new THREE.BufferAttribute(values,attr.itemSize));
      }
      const count = source.attributes.position.count;
      if (!geometry.attributes.uv) geometry.setAttribute('uv',new THREE.BufferAttribute(new Float32Array(count*2),2));
      if (source.index) geometry.setIndex(source.index.clone());
      else geometry.setIndex(Array.from({length:count},(_,i)=>i));
      geometry.applyMatrix4(object.matrixWorld);
      const offsets = new Float32Array(count*3);
      for (let i=0;i<count;i++) {
        offsets[i*3] = isCrown ? side : 0;
        offsets[i*3+1] = layer;
        offsets[i*3+2] = isCrown ? 0 : -side;
      }
      geometry.setAttribute('partOffset',new THREE.BufferAttribute(offsets,3));
      const key = object.material.uuid + ':' + detail + ':' + internal;
      if (!groups.has(key)) groups.set(key,{material:object.material,geometry:[],detail,internal});
      groups.get(key).geometry.push(geometry);
    });
    part.batched = true;
  }
  for (const group of groups.values()) {
    const geometry = mergeGeometries(group.geometry,false);
    const mesh = new THREE.Mesh(geometry,batchedMaterial(group.material));
    mesh.frustumCulled = false;
    mesh.userData.detail = group.detail;
    mesh.userData.internal = group.internal;
    batches.add(mesh);
    for (const item of group.geometry) item.dispose();
  }
  const bearings = positions.filter((part) => part.data.label.startsWith('Bola del rodamiento'));
  if (bearings.length) {
    const models = bearings.map((part) => part.root.getObjectByProperty('isMesh',true));
    const instance = new THREE.InstancedMesh(models[0].geometry,models[0].material,bearings.length);
    bearings.forEach((part,i) => {
      instance.setMatrixAt(i,models[i].matrixWorld);
      part.batched = true;
    });
    instance.name = 'Bearing balls';
    instance.userData.detail = true;
    instance.userData.internal = true;
    batches.add(instance);
  }
}

function register(gltf) {
  gltf.scene.updateMatrixWorld(true);
  const parts = [];
  gltf.scene.traverse((source) => {if (source.userData.part) parts.push(source);});
  for (const source of parts) {
    const data = source.userData;
    const origin = data.pivot ? new THREE.Vector3(...data.pivot) : source.getWorldPosition(new THREE.Vector3());
    const matrix = source.matrixWorld.clone();
    const root = new THREE.Group();
    root.position.copy(origin);
    watch.add(root);
    root.add(source);
    matrix.premultiply(new THREE.Matrix4().makeTranslation(-origin.x,-origin.y,-origin.z));
    matrix.decompose(source.position,source.quaternion,source.scale);
    const part = {root,origin,data,available:true,batched:false};
    positions.push(part);
    source.traverse((object) => {
      if (!object.isMesh) return;
      object.userData.item = part;
      if (data.part==='crystal') object.material = glass || prepareGlass(object.material);
      if (object.material.name === 'Synthetic ruby') {
        object.material.transmission = 0;
        object.material.color.setRGB(.56,.028,.075);
      }
      pickables.push(object);
    });
  }
  batchStatic();
  const select = $('part-list');
  positions.forEach((part,index)=>{
    const option = new Option(part.data.label,String(index));
    select.add(option);
  });
}

async function detailFinishes(model) {
  const finishes = model.parser.json.asset.extras?.finishes || {};
  const materials = new Set();
  watch.traverse((object) => {if (object.isMesh) materials.add(object.material);});
  const textures = new Map();
  try {
    await Promise.all([...materials].map(async (material) => {
      const finish = finishes[material.name];
      if (!finish) return;
      if (!textures.has(finish.asset)) textures.set(finish.asset,ktx.loadAsync('./assets/'+finish.asset));
      const texture = await textures.get(finish.asset);
      texture.wrapS = texture.wrapT = THREE.RepeatWrapping;
      texture.anisotropy = Math.min(4,renderer.capabilities.getMaxAnisotropy());
      const copies = [material,batchMaterials.get(material)].filter(Boolean);
      for (const copy of copies) {
        copy.normalMap = texture;
        copy.normalScale.set(finish.strength,finish.strength);
        copy.needsUpdate = true;
      }
      schedule();
    }));
  } catch (error) {
    console.warn('Acabados de respaldo',error);
  } finally {
    await Promise.allSettled(textures.values());
    ktx.dispose();
  }
}

function softLight(color,power,position) {
  const light = new THREE.DirectionalLight(color,power);
  light.position.set(...position);
  scene.add(light);
}

async function start() {
  try {
    renderer = new THREE.WebGLRenderer({alpha:true,antialias:true,powerPreference:'high-performance'});
  } catch {
    fail('Este navegador necesita WebGL 2 para abrir el visor.');
    return;
  }
  renderer.setClearColor(0,0);
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = .88;
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  viewport.appendChild(renderer.domElement);
  renderer.domElement.addEventListener('webglcontextlost',(event)=>{
    event.preventDefault();
    loaded = false;
    fail('Se ha interrumpido la conexión con la GPU.');
  });
  controls = new OrbitControls(camera,renderer.domElement);
  controls.enableDamping = true;
  controls.dampingFactor = .09;
  controls.zoomSpeed = .87;
  controls.rotateSpeed = .56;
  controls.panSpeed = .82;
  controls.minDistance = .20;
  controls.maxDistance = 35;
  controls.autoRotateSpeed = .63;
  controls.touches.ONE = THREE.TOUCH.ROTATE;
  controls.touches.TWO = THREE.TOUCH.DOLLY_PAN;
  controls.addEventListener('start',()=>{focus=null;schedule();});
  controls.addEventListener('change',schedule);
  camera.position.copy(defaultTarget).addScaledVector(hero,14.5);
  controls.target.copy(defaultTarget);
  new ResizeObserver(()=>{dimensions();schedule();}).observe(viewport);
  softLight(0xfff0da,.83,[-4,8,-2]);
  softLight(0xdce9ff,.52,[6,3,5]);
  softLight(0xffecd4,.48,[.6,-7,-5]);
  scene.add(new THREE.HemisphereLight(0xdfebff,0x53504c,.78));
  applyQuality(1);

  const environment = new RGBELoader().loadAsync('./assets/studio.hdr').then((texture)=>{
    const pmrem = new THREE.PMREMGenerator(renderer);
    scene.environment = pmrem.fromEquirectangular(texture).texture;
    texture.dispose();
    pmrem.dispose();
    schedule();
  }).catch((error)=>console.warn('Iluminación de respaldo',error));

  try {
    ktx = new KTX2Loader().setTranscoderPath('./assets/basis/').detectSupport(renderer);
    const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder).setKTX2Loader(ktx);
    const model = await loader.loadAsync('./assets/meridian.glb', (event) => {
      if (event.total) $('loading').querySelector('p').textContent = 'Cargando el reloj · ' + Math.round(100*event.loaded/event.total) + ' %';
    });
    register(model);
    await environment;
    loaded = true;
    showMode('assembled',true);
    updatePieces(0,true);
    changeStatus();
    renderer.render(scene,camera);
    $('loading').hidden = true;
    schedule();
    requestAnimationFrame(() => detailFinishes(model));
  } catch(error) {
    console.error(error);
    fail('El modelo no se ha podido cargar.');
  }
}

for (const button of modes) button.addEventListener('click',()=>showMode(button.dataset.mode));
$('explore').addEventListener('click',()=>showMode('exploded'));
$('explode').addEventListener('input',(event)=>separation(event.target.value));
$('part-list').addEventListener('change',(event)=>setSelection(event.target.value === '' ? null : positions[Number(event.target.value)]));
$('macro-part').addEventListener('change',(event)=>chooseMacro(event.target.value));
$('deselect').addEventListener('click',()=>setSelection(null));
$('isolate').addEventListener('click',()=>{
  if (!selected) return;
  isolated = isolated ? null : selected;
  $('isolate').textContent = isolated ? 'Mostrar conjunto' : 'Aislar pieza';
  flag($('isolate'), Boolean(isolated));
  if (isolated) aimPart(selected,true);
  visibility();
  schedule();
});
$('theme').addEventListener('click',()=>{
  const light = document.documentElement.classList.toggle('light');
  icon($('theme'),light?'moon':'sun');
  $('theme').setAttribute('aria-label',light?'Cambiar a fondo oscuro':'Cambiar a fondo claro');
});
$('run').addEventListener('click',()=>{running=!running;changeStatus();schedule();});
$('orbit').addEventListener('click',()=>{
  if (!controls) return;
  rotate = !rotate;
  controls.autoRotate = rotate;
  flag($('orbit'),rotate);
  schedule();
});
$('reset').addEventListener('click',()=>{
  rotate = false;
  if (controls) controls.autoRotate = false;
  flag($('orbit'),false);
  showMode('assembled',true);
});
function closeMenus() {
  for (const id of ['views','quality']) {
    $(id+'-menu').hidden = true;
    $(id).setAttribute('aria-expanded','false');
  }
}
for (const id of ['views','quality']) {
  $(id).addEventListener('click',()=>{
    const open = $(id+'-menu').hidden;
    closeMenus();
    $(id+'-menu').hidden = !open;
    $(id).setAttribute('aria-expanded',String(open));
  });
}
document.addEventListener('pointerdown',(event)=>{
  if (!event.target.closest('.dock')) closeMenus();
});
for (const button of document.querySelectorAll('[data-view]')) {
  button.addEventListener('click',()=>{
    if (!loaded) return;
    const origin = mode==='movement'?new THREE.Vector3(0,-.29,0):
      mode==='exploded'?new THREE.Vector3(0,-.55,0):defaultTarget;
    const distance = mode==='movement'?7.8:mode==='exploded'?22.05:14.5;
    setView(cameraPresets[button.dataset.view],distance,origin);
    closeMenus();
  });
}
for (const button of document.querySelectorAll('[data-quality]')) {
  button.addEventListener('click',()=>{
    if (!renderer) return;
    quality = button.dataset.quality;
    const levels = {auto:1,low:0,mid:1,high:2};
    for (const item of document.querySelectorAll('[data-quality]')) flag(item,item===button);
    applyQuality(levels[quality]);
    closeMenus();
  });
}
viewport.addEventListener('pointerdown',(event)=>{
  if (!event.isPrimary) {inputStart=null;return;}
  if (event.button===0) inputStart = [event.clientX,event.clientY];
});
viewport.addEventListener('pointerup',(event)=>{
  if (!loaded || !inputStart || !event.isPrimary) return;
  const distance = Math.hypot(event.clientX-inputStart[0],event.clientY-inputStart[1]);
  inputStart = null;
  if (distance > 6) return;
  const part = partAt(event);
  if (part && part!==selected) setSelection(part);
});
viewport.addEventListener('pointercancel',()=>{inputStart=null;});
document.addEventListener('keydown',(event)=>{
  if (event.key==='Escape') {closeMenus();setSelection(null);}
});
document.addEventListener('visibilitychange',()=>{
  if (document.hidden) {
    cancelAnimationFrame(frame);
    frame = 0;
    last = 0;
  } else {
    schedule();
  }
});

Object.defineProperty(window,'horologyMetrics',{value:()=>({
  mode,loaded,triangles:renderer?.info.render.triangles,drawCalls:renderer?.info.render.calls,
  parts:positions.length,level,averageFPS:average,frames:renderedFrames,explosion:amount,
})});
document.body.dataset.mode = mode;
start();
