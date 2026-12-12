import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// 管理端開發伺服器預設在 5762 port（後端的 CORS 設定也允許這個 port）。
// demo.py 用了 --port-base 時，會用環境變數 QUEUELESS_WEB_PORT 指定別的 port。
const envPort = Number(process.env.QUEUELESS_WEB_PORT)
export default defineConfig({
  plugins: [react()],
  server: { port: envPort > 0 ? envPort : 5762, strictPort: true },
})
