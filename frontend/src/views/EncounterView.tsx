import { AlertCircle, ArrowLeft } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { EncounterStepper } from '../components/clinical/EncounterStepper'
import { PatientBanner } from '../components/clinical/PatientBanner'
import { useClinicalStore } from '../store/clinicalStore'
import type { ClinicalStageId } from '../types/clinical'
import { CarePlanStep } from './steps/CarePlanStep'
import { DiagnosisStep } from './steps/DiagnosisStep'
import { DischargeStep } from './steps/DischargeStep'
import { IntakeStep } from './steps/IntakeStep'
import { OrdersStep } from './steps/OrdersStep'
import { ResultsStep } from './steps/ResultsStep'
import { WorkupStep } from './steps/WorkupStep'

export function EncounterView() {
  const { encId } = useParams<{ encId: string }>()
  const { encounters, patients, selectEncounter, selectPatient } = useClinicalStore()

  const targetEncId = encId || 'ENC-10023187'
  const encounter = encounters[targetEncId]
  const patient = encounter ? patients[encounter.patientId] : undefined

  const [currentStage, setCurrentStage] = useState<ClinicalStageId>(
    encounter ? encounter.currentStage : 'intake'
  )

  useEffect(() => {
    if (encounter) {
      setCurrentStage(encounter.currentStage)
      selectEncounter(encounter.id)
      selectPatient(encounter.patientId)
    }
  }, [encId, encounter?.currentStage])

  if (!encounter || !patient) {
    return (
      <div className="p-8 text-center max-w-md mx-auto space-y-4">
        <AlertCircle className="h-10 w-10 text-amber-600 mx-auto" />
        <h2 className="text-[18px] font-bold text-ink">Không tìm thấy ca bệnh</h2>
        <p className="text-[13px] text-ink-2">
          Hồ sơ lượt khám với mã <span className="font-mono font-semibold">{targetEncId}</span> không tồn tại trong hệ thống.
        </p>
        <Link
          to="/app/worklist"
          className="inline-flex items-center gap-2 rounded-lg border border-ink bg-ink px-4 py-2 text-[13px] font-medium text-surface"
        >
          <ArrowLeft className="h-4 w-4" />
          <span>Về danh sách làm việc</span>
        </Link>
      </div>
    )
  }

  const renderActiveStage = () => {
    switch (currentStage) {
      case 'intake':
        return (
          <IntakeStep
            patient={patient}
            encounter={encounter}
            onProceed={() => setCurrentStage('workup')}
          />
        )
      case 'workup':
        return (
          <WorkupStep
            patient={patient}
            encounter={encounter}
            onProceed={() => setCurrentStage('results')}
          />
        )
      case 'results':
        return (
          <ResultsStep
            patient={patient}
            encounter={encounter}
            onProceed={() => setCurrentStage('diagnosis')}
          />
        )
      case 'diagnosis':
        return (
          <DiagnosisStep
            patient={patient}
            encounter={encounter}
            onProceed={() => setCurrentStage('orders')}
          />
        )
      case 'orders':
        return (
          <OrdersStep
            patient={patient}
            encounter={encounter}
            onProceed={() => setCurrentStage('care')}
          />
        )
      case 'care':
        return (
          <CarePlanStep
            patient={patient}
            encounter={encounter}
            onProceed={() => setCurrentStage('discharge')}
          />
        )
      case 'discharge':
        return (
          <DischargeStep
            patient={patient}
            encounter={encounter}
          />
        )
      default:
        return null
    }
  }

  return (
    <div className="flex flex-col flex-1">
      {/* Sticky Top Patient Banner */}
      <PatientBanner patient={patient} encounter={encounter} />

      {/* 7-Step Navigation Bar */}
      <EncounterStepper
        encounter={encounter}
        currentStage={currentStage}
        onSelectStage={(stage) => setCurrentStage(stage)}
      />

      {/* Active Stage Body */}
      <div className="flex-1 p-6 max-w-7xl mx-auto w-full">
        {renderActiveStage()}
      </div>
    </div>
  )
}
