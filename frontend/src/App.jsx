import { Navigate, Route, Routes } from 'react-router-dom';
import ReaderPage from './features/reader/ReaderPage.jsx';
import HomePage from './pages/HomePage.jsx';
import NovelPage from './pages/NovelPage.jsx';

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<HomePage />} />
      <Route path="/novels/:novelId" element={<NovelPage />} />
      <Route
        path="/novels/:novelId/chapters/:chapterId"
        element={<ReaderPage />}
      />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
