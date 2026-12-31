// The few things that change from frame to frame and that every material needs.
import * as THREE from 'three/webgpu';
import { uniform } from 'three/tsl';

export const U = {
  time: uniform(0),
  boscoAutumn: uniform(0),
  rioDrop: uniform(.52),
  rioBow: uniform(new THREE.Vector4()),
  rioTrail: uniform(new THREE.Vector4()),
  rioRipple0: uniform(new THREE.Vector4()),
  rioRipple1: uniform(new THREE.Vector4()),
  rioRipple2: uniform(new THREE.Vector4()),
  rioRipple3: uniform(new THREE.Vector4()),
  rioLog0: uniform(new THREE.Vector4()),
  rioLog1: uniform(new THREE.Vector4()),
  rioLog2: uniform(new THREE.Vector4()),
  rioSlip: uniform(new THREE.Vector3()),
  camPos: uniform(new THREE.Vector3(0, 60, 0)),
  /** world -> the town's shadow map, and the coast road's (neither changes once built) */
  shadowMat: uniform(new THREE.Matrix4()),
  coastMat: uniform(new THREE.Matrix4()),
  /** world -> the shadow map that follows the car */
  carMat: uniform(new THREE.Matrix4()),
  /** world -> the car, for what its body does to the road under it */
  carMatrix: uniform(new THREE.Matrix4()),
  carInv: uniform(new THREE.Matrix4().makeTranslation(0, -900, 0)),
  waveAmp: uniform(new THREE.Vector3(1, 1, 1)),
};
