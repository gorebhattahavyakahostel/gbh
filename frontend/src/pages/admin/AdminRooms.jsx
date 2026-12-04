import React, { useEffect, useState } from 'react';
import { 
  Building2, User, Phone, Mail, CheckCircle2, Shield, 
  Users, IndianRupee, Calendar, Edit3, X, ArrowRight, 
  AlertCircle, Check, DollarSign, Calculator, ChevronRight, Plus, Loader2
} from 'lucide-react';
import api from '../../api/client';
import useBillingPeriods from '../../hooks/useBillingPeriods';
import { formatMonthYear } from '../../utils/dateFormat';

export default function AdminRooms() {
  const [rooms, setRooms] = useState([]);
  const [loading, setLoading] = useState(true);

  // Add Room Modal State
  const [showAddRoom, setShowAddRoom] = useState(false);
  const [newRoomNumber, setNewRoomNumber] = useState('');
  const [newFloor, setNewFloor] = useState('');
  const [newMonthlyRent, setNewMonthlyRent] = useState('1200');
  const [addRoomError, setAddRoomError] = useState('');
  const [addRoomSuccess, setAddRoomSuccess] = useState('');
  const [isAddingRoom, setIsAddingRoom] = useState(false);

  // Edit Representative Modal State
  const [editRoom, setEditRoom] = useState(null);
  const [repName, setRepName] = useState('');
  const [repEmail, setRepEmail] = useState('');
  const [repMobile, setRepMobile] = useState('');
  const [repError, setRepError] = useState('');
  const [repSuccess, setRepSuccess] = useState('');
  const [roomResidents, setRoomResidents] = useState([]);
  const [loadingResidents, setLoadingResidents] = useState(false);
  const [selectedResidentId, setSelectedResidentId] = useState('');

  // Room Details & Student Billing Modal State
  const [selectedRoomNumber, setSelectedRoomNumber] = useState(null);
  const [roomDetails, setRoomDetails] = useState(null);
  const [loadingDetails, setLoadingDetails] = useState(false);
  // '' means "the active billing month" (this used to be hard-coded to '2026-11')
  const [selectedPeriodChoice, setSelectedPeriod] = useState('');
  const { periods: billingPeriods, activePeriod } = useBillingPeriods();
  const selectedPeriod = selectedPeriodChoice || activePeriod;
  const [editingRent, setEditingRent] = useState(false);
  const [customRentValue, setCustomRentValue] = useState('');
  const [rentSaving, setRentSaving] = useState(false);
  const [rentMessage, setRentMessage] = useState({ type: '', text: '' });

  const fetchRooms = async () => {
    try {
      const res = await api.get('/rooms');
      if (res.data.success) {
        setRooms(res.data.data);
      }
    } catch (e) {
      // ignore
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchRooms();
  }, []);

  const openRoomDetails = async (roomNumber, period = selectedPeriod) => {
    setSelectedRoomNumber(roomNumber);
    setLoadingDetails(true);
    setRentMessage({ type: '', text: '' });
    setEditingRent(false);

    try {
      const res = await api.get(`/rooms/${roomNumber}/details?period=${period}`);
      if (res.data.success) {
        setRoomDetails(res.data.data);
        setCustomRentValue(res.data.data.monthly_rent || (roomNumber === 301 ? 2000 : 1200));
      }
    } catch (err) {
      setRentMessage({ type: 'error', text: err.response?.data?.error || 'Failed to load room details.' });
    } finally {
      setLoadingDetails(false);
    }
  };

  const handlePeriodChange = (newPeriod) => {
    setSelectedPeriod(newPeriod);
    if (selectedRoomNumber) {
      openRoomDetails(selectedRoomNumber, newPeriod);
    }
  };

  const handleSaveRent = async (e) => {
    e.preventDefault();
    if (!selectedRoomNumber) return;
    setRentSaving(true);
    setRentMessage({ type: '', text: '' });

    try {
      const rentNum = parseFloat(customRentValue);
      if (isNaN(rentNum) || rentNum < 0) {
        setRentMessage({ type: 'error', text: 'Please enter a valid non-negative rent amount.' });
        setRentSaving(false);
        return;
      }

      const res = await api.put(`/rooms/${selectedRoomNumber}/rent`, { monthly_rent: rentNum });
      if (res.data.success) {
        setRentMessage({ type: 'success', text: `Room ${selectedRoomNumber} rent updated to ₹${rentNum.toLocaleString('en-IN')}/month.` });
        setEditingRent(false);
        // Refresh details and rooms list
        await openRoomDetails(selectedRoomNumber, selectedPeriod);
        fetchRooms();
      }
    } catch (err) {
      setRentMessage({ type: 'error', text: err.response?.data?.error || 'Failed to update room rent.' });
    } finally {
      setRentSaving(false);
    }
  };

  const handleUpdateRep = async (e) => {
    e.preventDefault();
    setRepError('');
    setRepSuccess('');
    try {
      const res = await api.put(`/rooms/${editRoom.room_number}`, {
        representative: {
          name: repName,
          email: repEmail,
          mobile: repMobile
        }
      });
      if (res.data.success) {
        setRepSuccess(`Room ${editRoom.room_number} representative updated.`);
        fetchRooms();
        setTimeout(() => setEditRoom(null), 1500);
      }
    } catch (err) {
      setRepError(err.response?.data?.error || 'Failed to update representative.');
    }
  };

  const openEditRepModal = async (r) => {
    setEditRoom(r);
    setRepName(r.representative?.name || '');
    setRepEmail(r.representative?.email || '');
    setRepMobile(r.representative?.mobile || '');
    setRepError('');
    setRepSuccess('');
    setSelectedResidentId('');
    setLoadingResidents(true);
    try {
      const res = await api.get(`/rooms/${r.room_number}/residents`);
      if (res.data.success) {
        setRoomResidents(res.data.data);
      }
    } catch (e) {
      setRoomResidents([]);
    } finally {
      setLoadingResidents(false);
    }
  };

  const handleResidentSelect = (studentId) => {
    setSelectedResidentId(studentId);
    if (!studentId) return;
    const st = roomResidents.find((s) => s.student_id === studentId);
    if (st) {
      setRepName(st.name || '');
      setRepEmail(st.email || '');
      setRepMobile(st.mobile || '');
    }
  };

  const handleAddRoom = async (e) => {
    e.preventDefault();
    setAddRoomError('');
    setAddRoomSuccess('');
    setIsAddingRoom(true);

    try {
      const roomNum = parseInt(newRoomNumber);
      if (isNaN(roomNum) || roomNum <= 0) {
        setAddRoomError('Please provide a valid room number.');
        setIsAddingRoom(false);
        return;
      }
      const floorNum = newFloor !== '' ? parseInt(newFloor) : Math.floor(roomNum / 100);
      const rentNum = parseFloat(newMonthlyRent) || 1200;

      const res = await api.post('/rooms', {
        room_number: roomNum,
        floor: floorNum,
        monthly_rent: rentNum
      });
      if (res.data.success) {
        setAddRoomSuccess(res.data.message || `Room ${roomNum} added successfully.`);
        await fetchRooms();
        setTimeout(() => {
          setShowAddRoom(false);
          setNewRoomNumber('');
          setNewFloor('');
          setNewMonthlyRent('1200');
          setAddRoomSuccess('');
        }, 1200);
      }
    } catch (err) {
      setAddRoomError(err.response?.data?.error || 'Failed to add room.');
    } finally {
      setIsAddingRoom(false);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[400px]">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600"></div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Top Banner & Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-2 border-b border-slate-200 dark:border-slate-800">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <Building2 className="w-5 h-5 text-blue-600" />
            Mess Rooms & Rent Configuration ({rooms.length} Rooms)
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
            Default room rent is <strong className="text-slate-700 dark:text-slate-200">₹1,200/month</strong> (₹2,000 for Room 301). Click any room card to inspect residing students and automated expense-split bills.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => {
              setAddRoomError('');
              setAddRoomSuccess('');
              setShowAddRoom(true);
            }}
            className="flex items-center gap-2 px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-xl text-xs font-semibold shadow-xs transition-colors cursor-pointer"
          >
            <Plus className="w-4 h-4" />
            <span>Add Room</span>
          </button>
        </div>
      </div>

      {/* 19 Rooms Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-4">
        {rooms.map((r) => {
          const isActive = r.is_current_active;
          const rent = r.monthly_rent ?? (r.room_number === 301 ? 2000 : 1200);
          const studentCount = r.student_count ?? 0;

          return (
            <div
              key={r.room_number}
              onClick={() => openRoomDetails(r.room_number)}
              className={`group relative p-5 rounded-3xl border transition-all cursor-pointer hover:shadow-lg hover:-translate-y-0.5 ${
                isActive
                  ? 'bg-emerald-50/70 dark:bg-emerald-950/40 border-emerald-500 ring-2 ring-emerald-500/20 shadow-md'
                  : 'bg-white dark:bg-slate-900 border-slate-200 dark:border-slate-800 hover:border-blue-400 dark:hover:border-blue-600 shadow-xs'
              }`}
            >
              {/* Header: Floor & Active Status */}
              <div className="flex items-center justify-between mb-3">
                <span className="text-xs font-semibold px-2.5 py-0.5 rounded-full bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300">
                  Floor {r.floor}
                </span>
                {isActive ? (
                  <span className="text-[11px] font-bold px-2.5 py-0.5 rounded-full bg-emerald-500 text-white animate-pulse">
                    CURRENT ACTIVE
                  </span>
                ) : (
                  <span className="text-[11px] font-medium text-slate-400">
                    Inactive
                  </span>
                )}
              </div>

              {/* Room Title */}
              <div className="flex items-baseline justify-between mb-2">
                <h3 className="text-2xl font-black text-slate-900 dark:text-white group-hover:text-blue-600 transition-colors">
                  Room {r.room_number}
                </h3>
                <ChevronRight className="w-4 h-4 text-slate-300 group-hover:text-blue-500 group-hover:translate-x-1 transition-all" />
              </div>

              {/* Key Badges: Rent & Resident Count */}
              <div className="flex flex-wrap items-center gap-1.5 mb-3">
                <span className="inline-flex items-center gap-1 text-[11px] font-semibold px-2.5 py-1 rounded-lg bg-blue-50 dark:bg-blue-950/60 text-blue-700 dark:text-blue-300 border border-blue-200/60 dark:border-blue-900/60">
                  <IndianRupee className="w-3 h-3" />
                  ₹{rent.toLocaleString('en-IN')}/mo
                </span>
                <span className={`inline-flex items-center gap-1 text-[11px] font-semibold px-2.5 py-1 rounded-lg border ${
                  studentCount > 0
                    ? 'bg-purple-50 dark:bg-purple-950/60 text-purple-700 dark:text-purple-300 border-purple-200/60 dark:border-purple-900/60'
                    : 'bg-slate-50 dark:bg-slate-800 text-slate-400 border-slate-200 dark:border-slate-700'
                }`}>
                  <Users className="w-3 h-3" />
                  {studentCount} {studentCount === 1 ? 'resident' : 'residents'}
                </span>
              </div>

              {/* Representative Info */}
              <div className="space-y-1 text-xs text-slate-600 dark:text-slate-400 border-t border-slate-100 dark:border-slate-800 pt-3">
                <p className="font-semibold text-slate-800 dark:text-slate-200 truncate flex items-center gap-1.5">
                  <User className="w-3.5 h-3.5 text-slate-400 shrink-0" />
                  {r.representative?.name || 'No Rep Assigned'}
                </p>
                <p className="truncate text-slate-500 text-[11px] flex items-center gap-1.5">
                  <Mail className="w-3.5 h-3.5 text-slate-400 shrink-0" />
                  {r.representative?.email || '—'}
                </p>
                <p className="text-[11px] flex items-center gap-1.5">
                  <Phone className="w-3.5 h-3.5 text-slate-400 shrink-0" />
                  {r.representative?.mobile || '—'}
                </p>
              </div>

              {/* Action Buttons */}
              <div className="mt-4 pt-2 border-t border-slate-100 dark:border-slate-800/60 flex items-center gap-2">
                <button
                  type="button"
                  onClick={(e) => {
                    e.stopPropagation();
                    openRoomDetails(r.room_number);
                  }}
                  className="flex-1 py-1.5 px-2 rounded-xl bg-blue-50 hover:bg-blue-100 dark:bg-blue-950/60 dark:hover:bg-blue-900/60 text-blue-700 dark:text-blue-300 text-xs font-semibold transition-colors flex items-center justify-center gap-1"
                >
                  <Calculator className="w-3.5 h-3.5" />
                  View Bills
                </button>
                <button
                  type="button"
                  onClick={(e) => {
                    e.stopPropagation();
                    openEditRepModal(r);
                  }}
                  className="py-1.5 px-2.5 rounded-xl bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-300 text-xs font-semibold transition-colors flex items-center gap-1 cursor-pointer"
                  title="Edit Representative"
                >
                  <Edit3 className="w-3.5 h-3.5" />
                  Edit Rep
                </button>
              </div>
            </div>
          );
        })}
      </div>

      {/* Room Details & Student Billing Modal */}
      {selectedRoomNumber && (
        <div className="fixed inset-0 z-50 bg-black/60 backdrop-blur-xs flex items-center justify-center p-3 sm:p-6 overflow-y-auto">
          <div className="bg-white dark:bg-slate-900 rounded-3xl max-w-4xl w-full border border-slate-200 dark:border-slate-800 shadow-2xl overflow-hidden my-auto">
            {/* Modal Header */}
            <div className="px-6 py-4 bg-slate-50 dark:bg-slate-800/50 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-2xl bg-blue-600 text-white font-black text-lg flex items-center justify-center shadow-xs">
                  {selectedRoomNumber}
                </div>
                <div>
                  <h2 className="text-lg font-bold text-slate-900 dark:text-white flex items-center gap-2">
                    Room {selectedRoomNumber} Details & Student Bills
                    {roomDetails?.is_current_active && (
                      <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-emerald-500 text-white animate-pulse">
                        ACTIVE MESS ROOM
                      </span>
                    )}
                  </h2>
                  <p className="text-xs text-slate-500 dark:text-slate-400">
                    Floor {roomDetails?.floor || '—'} • Rep: {roomDetails?.representative?.name || 'None'} ({roomDetails?.representative?.mobile || 'No Phone'})
                  </p>
                </div>
              </div>
              <button
                onClick={() => setSelectedRoomNumber(null)}
                className="p-2 text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 hover:bg-slate-200 dark:hover:bg-slate-800 rounded-xl transition-colors"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {loadingDetails ? (
              <div className="p-12 flex flex-col items-center justify-center gap-3">
                <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600"></div>
                <p className="text-xs text-slate-500">Calculating student bills based on uploaded expenses...</p>
              </div>
            ) : roomDetails ? (
              <div className="p-6 space-y-6 max-h-[80vh] overflow-y-auto">
                {/* Rent Configuration Card */}
                <div className="p-4 rounded-2xl bg-gradient-to-r from-blue-50/70 to-indigo-50/70 dark:from-blue-950/30 dark:to-indigo-950/30 border border-blue-200/80 dark:border-blue-900/60">
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="text-xs font-bold uppercase tracking-wider text-blue-700 dark:text-blue-300">
                          Configured Room Rent
                        </span>
                        <span className="text-xs px-2 py-0.5 rounded-md bg-white dark:bg-slate-800 text-slate-600 dark:text-slate-300 font-semibold border border-blue-200 dark:border-slate-700">
                          {selectedRoomNumber === 301 ? 'Default ₹2,000' : 'Default ₹1,200'}
                        </span>
                      </div>
                      <p className="text-2xl font-black text-slate-900 dark:text-white mt-1">
                        ₹{(roomDetails.monthly_rent || 1200).toLocaleString('en-IN')}
                        <span className="text-xs font-normal text-slate-500 ml-1">/ month per resident</span>
                      </p>
                    </div>

                    {!editingRent ? (
                      <button
                        type="button"
                        onClick={() => {
                          setEditingRent(true);
                          setRentMessage({ type: '', text: '' });
                        }}
                        className="self-start sm:self-auto px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold rounded-xl shadow-xs transition-colors flex items-center gap-1.5"
                      >
                        <Edit3 className="w-3.5 h-3.5" />
                        Edit Room Rent
                      </button>
                    ) : (
                      <form onSubmit={handleSaveRent} className="flex flex-wrap items-center gap-2">
                        <div className="relative">
                          <IndianRupee className="w-4 h-4 absolute left-3 top-2.5 text-slate-400" />
                          <input
                            type="number"
                            min="0"
                            step="50"
                            required
                            value={customRentValue}
                            onChange={(e) => setCustomRentValue(e.target.value)}
                            placeholder="1200"
                            className="w-32 pl-8 pr-3 py-1.5 text-sm font-bold bg-white dark:bg-slate-800 border border-blue-300 dark:border-blue-700 rounded-xl text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-blue-500"
                          />
                        </div>
                        <div className="flex items-center gap-1">
                          <button
                            type="button"
                            onClick={() => setCustomRentValue('1200')}
                            className="px-2 py-1 text-[11px] font-semibold bg-white dark:bg-slate-800 border rounded-lg hover:bg-slate-100"
                            title="Reset to Standard Default"
                          >
                            ₹1,200
                          </button>
                          <button
                            type="button"
                            onClick={() => setCustomRentValue('2000')}
                            className="px-2 py-1 text-[11px] font-semibold bg-white dark:bg-slate-800 border rounded-lg hover:bg-slate-100"
                            title="Set to Room 301 Rate"
                          >
                            ₹2,000
                          </button>
                        </div>
                        <button
                          type="submit"
                          disabled={rentSaving}
                          className="px-3.5 py-1.5 bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold rounded-xl transition-colors disabled:opacity-50"
                        >
                          {rentSaving ? 'Saving...' : 'Save'}
                        </button>
                        <button
                          type="button"
                          onClick={() => setEditingRent(false)}
                          className="px-3 py-1.5 bg-slate-200 dark:bg-slate-700 text-slate-700 dark:text-slate-300 text-xs font-semibold rounded-xl"
                        >
                          Cancel
                        </button>
                      </form>
                    )}
                  </div>

                  {rentMessage.text && (
                    <div className={`mt-3 p-2.5 rounded-xl text-xs flex items-center gap-2 ${
                      rentMessage.type === 'error'
                        ? 'bg-rose-100 text-rose-700 dark:bg-rose-950 dark:text-rose-300'
                        : 'bg-emerald-100 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300'
                    }`}>
                      {rentMessage.type === 'error' ? <AlertCircle className="w-4 h-4" /> : <Check className="w-4 h-4" />}
                      <span>{rentMessage.text}</span>
                    </div>
                  )}
                </div>

                {/* Period Selector & Rates Banner */}
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 p-3.5 bg-slate-50 dark:bg-slate-800/40 rounded-2xl border border-slate-200 dark:border-slate-800 text-xs">
                  <div className="flex items-center gap-2">
                    <Calendar className="w-4 h-4 text-blue-600" />
                    <span className="font-semibold text-slate-700 dark:text-slate-300">Billing Period:</span>
                    <select
                      value={selectedPeriod}
                      onChange={(e) => handlePeriodChange(e.target.value)}
                      className="px-3 py-1 bg-white dark:bg-slate-800 border border-slate-300 dark:border-slate-700 rounded-xl font-bold text-slate-900 dark:text-white"
                    >
                      {billingPeriods.map((p) => (
                        <option key={p} value={p}>
                          {formatMonthYear(p)}{p === activePeriod ? ' (Active)' : ''}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className="flex items-center gap-3 text-slate-600 dark:text-slate-400">
                    <span>M.P.D (Food Rate): <strong className="text-slate-900 dark:text-white">₹{roomDetails.mpd.toFixed(2)}/day</strong></span>
                    <span>•</span>
                    <span>Common Share: <strong className="text-slate-900 dark:text-white">₹{roomDetails.common_charge.toFixed(2)}</strong></span>
                  </div>
                </div>

                {/* Room Aggregate Summary Stats */}
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                  <div className="p-3.5 rounded-2xl bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-800">
                    <p className="text-[11px] font-semibold text-slate-500 uppercase">Residents</p>
                    <p className="text-xl font-black text-slate-900 dark:text-white mt-1">
                      {roomDetails.total_students} <span className="text-xs font-normal text-slate-500">students</span>
                    </p>
                  </div>
                  <div className="p-3.5 rounded-2xl bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-800">
                    <p className="text-[11px] font-semibold text-slate-500 uppercase">Room Days Present</p>
                    <p className="text-xl font-black text-slate-900 dark:text-white mt-1">
                      {roomDetails.summary?.total_days_present || 0} <span className="text-xs font-normal text-slate-500">days</span>
                    </p>
                  </div>
                  <div className="p-3.5 rounded-2xl bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-800">
                    <p className="text-[11px] font-semibold text-slate-500 uppercase">Room Mess Bills</p>
                    <p className="text-xl font-black text-slate-900 dark:text-white mt-1">
                      ₹{(roomDetails.summary?.total_mess_bill || 0).toLocaleString('en-IN')}
                    </p>
                  </div>
                  <div className="p-3.5 rounded-2xl bg-blue-50 dark:bg-blue-950/40 border border-blue-200 dark:border-blue-900">
                    <p className="text-[11px] font-semibold text-blue-700 dark:text-blue-300 uppercase">Total Room Payable</p>
                    <p className="text-xl font-black text-blue-700 dark:text-blue-300 mt-1">
                      ₹{(roomDetails.summary?.total_payable || 0).toLocaleString('en-IN')}
                    </p>
                  </div>
                </div>

                {/* Residing Students & Automated Bill Calculation Table */}
                <div>
                  <div className="flex items-center justify-between mb-3">
                    <h4 className="text-sm font-bold text-slate-900 dark:text-white flex items-center gap-2">
                      <Users className="w-4 h-4 text-blue-600" />
                      Student Residents & Calculated Bills ({roomDetails.students?.length || 0})
                    </h4>
                    <span className="text-[11px] text-slate-500">
                      Formula: (Days Present × M.P.D) + Common + Rent
                    </span>
                  </div>

                  {roomDetails.students && roomDetails.students.length > 0 ? (
                    <div className="overflow-x-auto border border-slate-200 dark:border-slate-800 rounded-2xl shadow-xs">
                      <table className="w-full text-left text-xs">
                        <thead className="bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 uppercase text-[10px] tracking-wider font-bold">
                          <tr>
                            <th className="py-2.5 px-3">Student</th>
                            <th className="py-2.5 px-3 text-center">Status</th>
                            <th className="py-2.5 px-3 text-center">Month</th>
                            <th className="py-2.5 px-3 text-center">Reductions</th>
                            <th className="py-2.5 px-3 text-center">Present</th>
                            <th className="py-2.5 px-3 text-right">Food Share</th>
                            <th className="py-2.5 px-3 text-right">Common</th>
                            <th className="py-2.5 px-3 text-right font-bold text-slate-900 dark:text-white">Mess Bill</th>
                            <th className="py-2.5 px-3 text-right">Rent</th>
                            <th className="py-2.5 px-3 text-right font-black text-blue-600 dark:text-blue-400">Total Payable</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-100 dark:divide-slate-800 text-slate-700 dark:text-slate-300">
                          {roomDetails.students.map((s) => (
                            <tr key={s.student_id} className="hover:bg-slate-50 dark:hover:bg-slate-800/50">
                              <td className="py-3 px-3">
                                <p className="font-bold text-slate-900 dark:text-white">{s.name}</p>
                                <p className="text-[11px] text-blue-600 dark:text-blue-400 font-mono">{s.student_id}</p>
                                <p className="text-[10px] text-slate-400">{s.email || s.mobile}</p>
                              </td>
                              <td className="py-3 px-3 text-center">
                                <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                                  s.account_status === 'active'
                                    ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300'
                                    : 'bg-amber-100 text-amber-700 dark:bg-amber-950 dark:text-amber-300'
                                }`}>
                                  {s.account_status}
                                </span>
                              </td>
                              <td className="py-3 px-3 text-center font-mono">{s.days_in_month}d</td>
                              <td className="py-3 px-3 text-center font-mono">
                                {s.reduction_days > 0 ? (
                                  <span className="text-amber-600 font-bold">-{s.reduction_days}d</span>
                                ) : (
                                  <span className="text-slate-400">0d</span>
                                )}
                              </td>
                              <td className="py-3 px-3 text-center font-bold text-slate-900 dark:text-white font-mono">
                                {s.days_present}d
                              </td>
                              <td className="py-3 px-3 text-right font-mono">
                                ₹{s.food_cost.toFixed(2)}
                              </td>
                              <td className="py-3 px-3 text-right font-mono">
                                ₹{s.common_cost.toFixed(2)}
                              </td>
                              <td className="py-3 px-3 text-right font-bold text-slate-900 dark:text-white font-mono">
                                ₹{s.mess_bill.toLocaleString('en-IN')}
                              </td>
                              <td className="py-3 px-3 text-right font-mono text-slate-600 dark:text-slate-400">
                                ₹{s.room_rent.toLocaleString('en-IN')}
                              </td>
                              <td className="py-3 px-3 text-right font-black text-blue-600 dark:text-blue-400 font-mono text-sm">
                                ₹{s.total_payable.toLocaleString('en-IN')}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                        <tfoot className="bg-slate-50 dark:bg-slate-800/80 font-bold border-t border-slate-200 dark:border-slate-700 text-slate-900 dark:text-white">
                          <tr>
                            <td colSpan="4" className="py-3 px-3 text-slate-500 uppercase text-[10px]">Room Totals</td>
                            <td className="py-3 px-3 text-center font-mono">{roomDetails.summary?.total_days_present}d</td>
                            <td colSpan="2" className="py-3 px-3"></td>
                            <td className="py-3 px-3 text-right font-mono">₹{roomDetails.summary?.total_mess_bill?.toLocaleString('en-IN')}</td>
                            <td className="py-3 px-3 text-right font-mono">₹{roomDetails.summary?.total_room_rent?.toLocaleString('en-IN')}</td>
                            <td className="py-3 px-3 text-right font-mono text-blue-600 dark:text-blue-400 text-sm">
                              ₹{roomDetails.summary?.total_payable?.toLocaleString('en-IN')}
                            </td>
                          </tr>
                        </tfoot>
                      </table>
                    </div>
                  ) : (
                    <div className="p-8 text-center bg-slate-50 dark:bg-slate-800/30 border border-slate-200 dark:border-slate-800 rounded-2xl">
                      <Users className="w-8 h-8 text-slate-300 mx-auto mb-2" />
                      <p className="text-sm font-semibold text-slate-700 dark:text-slate-300">
                        No students currently residing in Room {selectedRoomNumber}
                      </p>
                      <p className="text-xs text-slate-400 mt-1">
                        Students can be assigned to Room {selectedRoomNumber} from the Students Management page.
                      </p>
                    </div>
                  )}
                </div>
              </div>
            ) : null}

            {/* Modal Footer */}
            <div className="px-6 py-3.5 bg-slate-50 dark:bg-slate-800/50 border-t border-slate-200 dark:border-slate-800 flex justify-end">
              <button
                type="button"
                onClick={() => setSelectedRoomNumber(null)}
                className="px-5 py-2 bg-slate-200 dark:bg-slate-700 hover:bg-slate-300 dark:hover:bg-slate-600 text-slate-800 dark:text-slate-200 text-xs font-semibold rounded-xl transition-colors"
              >
                Close Details
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Edit Representative Modal */}
      {editRoom && (
        <div className="fixed inset-0 z-50 bg-black/50 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white dark:bg-slate-900 rounded-3xl p-6 max-w-md w-full border border-slate-200 dark:border-slate-800 shadow-xl space-y-4">
            <h3 className="text-base font-bold text-slate-900 dark:text-white">
              Representative for Room {editRoom.room_number}
            </h3>

            {repError && <div className="p-3 bg-rose-50 text-rose-600 text-xs rounded-xl">{repError}</div>}
            {repSuccess && <div className="p-3 bg-emerald-50 text-emerald-600 text-xs rounded-xl">{repSuccess}</div>}

            <form onSubmit={handleUpdateRep} className="space-y-3 text-xs">
              <div>
                <label className="block text-slate-500 font-semibold mb-1">
                  Select Representative from Room {editRoom.room_number} Residents
                </label>
                {loadingResidents ? (
                  <div className="flex items-center gap-2 py-2 text-xs text-slate-500">
                    <Loader2 className="w-3.5 h-3.5 animate-spin text-blue-600" />
                    <span>Loading residing students...</span>
                  </div>
                ) : (
                  <select
                    value={selectedResidentId}
                    onChange={(e) => handleResidentSelect(e.target.value)}
                    className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border rounded-xl font-medium"
                  >
                    <option value="">-- Choose a student residing in Room {editRoom.room_number} --</option>
                    {roomResidents.map((st) => (
                      <option key={st.student_id} value={st.student_id}>
                        {st.name} ({st.student_id}) — {st.email || st.mobile}
                      </option>
                    ))}
                  </select>
                )}
                {roomResidents.length === 0 && !loadingResidents && (
                  <p className="text-[11px] text-amber-600 dark:text-amber-400 mt-1">
                    No active students currently reside in Room {editRoom.room_number}. You can enter details manually below.
                  </p>
                )}
              </div>
              <div>
                <label className="block text-slate-500 font-semibold mb-1">Representative Name</label>
                <input
                  type="text"
                  required
                  value={repName}
                  onChange={(e) => setRepName(e.target.value)}
                  placeholder="Representative Full Name"
                  className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border rounded-xl"
                />
              </div>
              <div>
                <label className="block text-slate-500 font-semibold mb-1">Email Address</label>
                <input
                  type="email"
                  required
                  value={repEmail}
                  onChange={(e) => setRepEmail(e.target.value)}
                  placeholder="example@gmail.com"
                  className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border rounded-xl"
                />
              </div>
              <div>
                <label className="block text-slate-500 font-semibold mb-1">Mobile Number</label>
                <input
                  type="text"
                  required
                  value={repMobile}
                  onChange={(e) => setRepMobile(e.target.value)}
                  placeholder="9876543206"
                  className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border rounded-xl"
                />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setEditRoom(null)}
                  className="px-4 py-2 text-slate-600 hover:bg-slate-100 rounded-xl"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 bg-blue-600 text-white font-semibold rounded-xl"
                >
                  Save Representative
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Add Room Modal */}
      {showAddRoom && (
        <div className="fixed inset-0 z-50 bg-black/50 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white dark:bg-slate-900 rounded-3xl p-6 max-w-md w-full border border-slate-200 dark:border-slate-800 shadow-xl space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-base font-bold text-slate-900 dark:text-white flex items-center gap-2">
                <Building2 className="w-5 h-5 text-blue-600" />
                Add New Mess Room
              </h3>
              <button
                onClick={() => setShowAddRoom(false)}
                className="text-slate-400 hover:text-slate-600 p-1 rounded-lg"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            {addRoomError && <div className="p-3 bg-rose-50 text-rose-600 text-xs rounded-xl">{addRoomError}</div>}
            {addRoomSuccess && <div className="p-3 bg-emerald-50 text-emerald-600 text-xs rounded-xl">{addRoomSuccess}</div>}

            <form onSubmit={handleAddRoom} className="space-y-3 text-xs">
              <div>
                <label className="block text-slate-500 font-semibold mb-1">Room Number</label>
                <input
                  type="number"
                  required
                  min="101"
                  value={newRoomNumber}
                  onChange={(e) => {
                    const val = e.target.value;
                    setNewRoomNumber(val);
                    if (val && !newFloor) {
                      setNewFloor(String(Math.floor(parseInt(val) / 100)));
                    }
                  }}
                  placeholder="e.g. 207 or 302"
                  className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border rounded-xl"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-slate-500 font-semibold mb-1">Floor</label>
                  <input
                    type="number"
                    value={newFloor}
                    onChange={(e) => setNewFloor(e.target.value)}
                    placeholder="e.g. 2"
                    className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border rounded-xl"
                  />
                </div>
                <div>
                  <label className="block text-slate-500 font-semibold mb-1">Monthly Rent (₹)</label>
                  <input
                    type="number"
                    required
                    min="0"
                    step="100"
                    value={newMonthlyRent}
                    onChange={(e) => setNewMonthlyRent(e.target.value)}
                    placeholder="1200"
                    className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border rounded-xl"
                  />
                </div>
              </div>

              <p className="text-[11px] text-slate-400">
                A default mess representative account (<code>messroom{newRoomNumber || 'XXX'}@ghb.com</code>) will automatically be provisioned for mess rotations.
              </p>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowAddRoom(false)}
                  className="px-4 py-2 text-slate-600 hover:bg-slate-100 dark:hover:bg-slate-800 rounded-xl"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={isAddingRoom}
                  className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white font-semibold rounded-xl flex items-center gap-1.5 disabled:opacity-50"
                >
                  {isAddingRoom ? (
                    <>
                      <Loader2 className="w-3.5 h-3.5 animate-spin" />
                      <span>Creating...</span>
                    </>
                  ) : (
                    <>
                      <Plus className="w-3.5 h-3.5" />
                      <span>Create Room</span>
                    </>
                  )}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
