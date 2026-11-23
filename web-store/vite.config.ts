import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// 開發伺服器固定在 5174 port（後端的 CORS 設定也是允許這個 port）
export default defineConfig({
  plugins: [react()],
  server: { port: 5174, strictPort: true },
})
