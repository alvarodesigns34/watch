# HOROLOGY · Meridian 01

Visor WebGL 2 de un reloj original de 41 mm y su calibre automático M01. El despiece y la animación son interpretaciones visuales de la arquitectura de un reloj mecánico.

`dist/` contiene la aplicación estática lista para Sites. `production/meridian.blend` contiene la escena editable con los mapas empaquetados. `production/build_watch.py` genera la geometría, los materiales, las UV, los mapas de normales, la iluminación de estudio y el GLB de trabajo.

## Reproducir la producción

Blender 4.3 incluye NumPy. La compresión de texturas usa Khronos KTX-Software 4.4.2, con `ktx` en la ruta de ejecutables.

```sh
npm ci
blender -b -t 6 --python-exit-code 1 --python production/build_watch.py
npx gltf-transform uastc dist/assets/meridian.raw.glb /tmp/meridian-uastc.glb --level 2 --rdo --rdo-lambda .68 --zstd 17
npx gltf-transform meshopt /tmp/meridian-uastc.glb /tmp/meridian-packed.glb
python3 production/stage_finishes.py /tmp/meridian-packed.glb dist/assets/meridian.glb
npx esbuild src/viewer.js --bundle --minify --format=esm --outfile=dist/viewer.js
```

La primera carga contiene el modelo Meshopt y el entorno HDR. Los normal maps KTX2 se transcodifican en segundo plano. Los perfiles gráficos controlan la resolución y la visibilidad de detalles pequeños. Las superficies estáticas se agrupan por material y se desplazan como piezas separadas en el sombreador. Las bolas del rodamiento usan instancias. La selección usa los pivotes y las mallas individuales de Blender, incluso cuando las superficies visibles están agrupadas.

Referencia de arquitectura de carga y cojinetes de rubí: [Seiko, Movement](https://www.seikowatches.com/us-en/products/presage/presage-movement-info).

## Añadir a la pantalla de inicio

Abre [HOROLOGY en GitHub Pages](https://alvarodesigns34.github.io/watch/) en Safari. Pulsa **Compartir → Añadir a pantalla de inicio**. Activa **Abrir como app web** si Safari muestra esa opción.

La primera visita requiere conexión para guardar la geometría, los materiales y el visor. Una vez instalada la caché, la aplicación también abre sin conexión. Al actualizar recursos, cambia la versión de caché en `dist/sw.js` y vuelve a publicar el contenido de `dist/` en la rama `gh-pages`.
