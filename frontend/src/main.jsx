import React from 'react';
import { createRoot } from 'react-dom/client';
import '@fontsource-variable/bricolage-grotesque';
import '@fontsource-variable/instrument-sans';
import '@fontsource/noto-sans-tamil/latin-400.css';
import '@fontsource/noto-sans-tamil/latin-700.css';
import '@fontsource/noto-sans-tamil/tamil-400.css';
import '@fontsource/noto-sans-tamil/tamil-700.css';
import App from './App.jsx';
import MaatramExperience from './components/MaatramExperience.jsx';
import MaatramPointerEffects from './components/MaatramPointerEffects.jsx';
import './styles.css';
import './components/components.css';
import './styles/apple-maatram.css';
import './styles/maatram-immersive.css';
import './styles/maatram-effect-library.css';

createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <MaatramPointerEffects />
    <MaatramExperience />
    <App />
  </React.StrictMode>,
);