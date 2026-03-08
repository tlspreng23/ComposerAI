import { useState, useEffect, useCallback } from 'react';
import api from '../utils/api';

export default function useProject(projectId) {
  const [project, setProject] = useState(null);
  const [sections, setSections] = useState([]);
  const [arrangements, setArrangements] = useState([]);
  const [loading, setLoading] = useState(false);

  const fetchProject = useCallback(async () => {
    if (!projectId) return;
    setLoading(true);
    try {
      const [projRes, secRes, arrRes] = await Promise.all([
        api.get(`/projects/${projectId}`),
        api.get(`/sections/${projectId}`),
        api.get(`/arrangements/${projectId}`),
      ]);
      setProject(projRes.data);
      setSections(secRes.data);
      setArrangements(arrRes.data);
    } catch (err) {
      console.error('Failed to fetch project:', err);
    }
    setLoading(false);
  }, [projectId]);

  useEffect(() => {
    fetchProject();
  }, [fetchProject]);

  const fetchSections = useCallback(async () => {
    if (!projectId) return;
    const res = await api.get(`/sections/${projectId}`);
    setSections(res.data);
  }, [projectId]);

  const fetchTakes = useCallback(async (sectionId) => {
    const res = await api.get(`/takes/section/${sectionId}`);
    return res.data;
  }, []);

  const selectTake = useCallback(async (takeId) => {
    await api.put(`/takes/${takeId}/select`);
    await fetchSections();
  }, [fetchSections]);

  const createArrangement = useCallback(async (name, sectionOrder, takeSelections) => {
    const res = await api.post(`/arrangements/${projectId}`, {
      name,
      section_order: sectionOrder,
      take_selections: takeSelections,
    });
    setArrangements(prev => [res.data, ...prev]);
    return res.data;
  }, [projectId]);

  const generateScore = useCallback(async (arrangementId, instrument, grid) => {
    const res = await api.post(
      `/arrangements/${arrangementId}/generate-score`,
      null,
      { params: { instrument, grid } }
    );
    return res.data;
  }, []);

  const autoArrange = useCallback(async (instrument = 'piano', grid = '16th') => {
    const res = await api.post(
      `/arrangements/${projectId}/auto-arrange`,
      null,
      { params: { instrument, grid } }
    );
    // Refresh project data after auto-arrangement
    await fetchProject();
    return res.data;
  }, [projectId, fetchProject]);

  return {
    project,
    sections,
    arrangements,
    loading,
    refresh: fetchProject,
    fetchSections,
    fetchTakes,
    selectTake,
    createArrangement,
    generateScore,
    autoArrange,
  };
}
