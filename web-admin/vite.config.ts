import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// 管理端開發伺服器固定在 5175 port（後端的 CORS 設定也允許這個 port）
export default defineConfig({
  plugins: [react()],
  server: { port: 5175, strictPort: true },
})
