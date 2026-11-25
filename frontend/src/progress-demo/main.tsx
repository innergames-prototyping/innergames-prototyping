// Scaffolding: a page to try the three progress views on a run. Remove this folder and
// progress-demo.html when the views are settled. See src/progress/README.md.
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import '../index.css'
import { Demo } from './Demo'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <Demo />
  </StrictMode>,
)
