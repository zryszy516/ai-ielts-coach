import { ConfigProvider } from "antd";
import zhCN from "antd/locale/zh_CN";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { AppLayout } from "./components/AppLayout";
import { Coach } from "./pages/Coach";
import { Dashboard } from "./pages/Dashboard";
import { History } from "./pages/History";
import { Materials } from "./pages/Materials";
import { Profile } from "./pages/Profile";
import { SpeakingTraining } from "./pages/SpeakingTraining";
import { Vocabulary } from "./pages/Vocabulary";
import { WritingCorrection } from "./pages/WritingCorrection";

export default function App() {
  return (
    <ConfigProvider
      locale={zhCN}
      theme={{
        token: {
          colorPrimary: "#1d5c63",
          borderRadius: 8,
          fontFamily: "Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif"
        }
      }}
    >
      <BrowserRouter>
        <Routes>
          <Route element={<AppLayout />}>
            <Route path="/" element={<Dashboard />} />
            <Route path="/profile" element={<Profile />} />
            <Route path="/materials" element={<Materials />} />
            <Route path="/speaking" element={<SpeakingTraining />} />
            <Route path="/writing" element={<WritingCorrection />} />
            <Route path="/vocabulary" element={<Vocabulary />} />
            <Route path="/history" element={<History />} />
            <Route path="/coach" element={<Coach />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </ConfigProvider>
  );
}
