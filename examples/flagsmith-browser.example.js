// Guarded example of the current Development SDK test configuration.
// The standalone index.html contains the user-facing, explicit opt-in flow.
// Never pass a Production key or a real identity. This module does not run on import.
import flagsmith from '@flagsmith/flagsmith';

const FLAG_KEY = 'checkout_button_copy';
const METRIC_EVENT = 'review_started';
const SYNTHETIC_ID = 'fp_synth_checkout_001';

// A failed flush may still have reached Flagsmith; inspect results before retrying.
let exposureAttempted = false;
let exposureReadyForConversion = false;
let conversionAttempted = false;

export async function runDevelopmentExposure({ confirmedDevelopment, environmentID }) {
  if (exposureAttempted) throw new Error('An exposure attempt already ran in this module session; check Development results before retrying.');
  if (confirmedDevelopment !== true) throw new Error('Confirm the Development environment first.');
  if (typeof environmentID !== 'string' || !environmentID.trim()) {
    throw new Error('Missing Development client-side environment key.');
  }
  exposureAttempted = true;
  await flagsmith.init({ environmentID: environmentID.trim(), enableEvents: true });
  await flagsmith.identify(SYNTHETIC_ID);
  const flag = await flagsmith.getExperimentFlag(FLAG_KEY); // records exposure on evaluation
  await flagsmith.flushEvents();
  if (flag?.value == null) throw new Error('No experiment variation returned; check Development results before retrying.');
  exposureReadyForConversion = true;
  return flag.value;
}

// Call only after an explicit synthetic conversion action in the test UI.
export async function recordSyntheticConversion({ confirmedDevelopment }) {
  if (conversionAttempted) throw new Error('A conversion attempt already ran in this module session; check Development results before retrying.');
  if (!exposureReadyForConversion) throw new Error('Run and verify the synthetic exposure first.');
  if (confirmedDevelopment !== true) throw new Error('Confirm the Development environment first.');
  conversionAttempted = true;
  flagsmith.trackEvent(METRIC_EVENT); // must exactly match the configured metric event key
  await flagsmith.flushEvents();
}
