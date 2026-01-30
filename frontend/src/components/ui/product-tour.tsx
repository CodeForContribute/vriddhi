'use client';

import { useState, useEffect, useCallback } from 'react';
import { X, ChevronLeft, ChevronRight, HelpCircle } from 'lucide-react';
import { Button } from './button';
import { cn } from '@/lib/utils';

export interface TourStep {
  target: string; // CSS selector for the element to highlight
  title: string;
  content: string;
  placement?: 'top' | 'bottom' | 'left' | 'right';
}

interface ProductTourProps {
  steps: TourStep[];
  tourId: string; // Unique ID to track completion in localStorage
  onComplete?: () => void;
  onSkip?: () => void;
}

const TOUR_STORAGE_KEY = 'vriddhi-tours-completed';

export function ProductTour({ steps, tourId, onComplete, onSkip }: ProductTourProps) {
  const [isActive, setIsActive] = useState(false);
  const [currentStep, setCurrentStep] = useState(0);
  const [targetRect, setTargetRect] = useState<DOMRect | null>(null);

  // Check if tour was already completed
  useEffect(() => {
    const completed = localStorage.getItem(TOUR_STORAGE_KEY);
    const completedTours = completed ? JSON.parse(completed) : [];

    if (!completedTours.includes(tourId)) {
      // Delay start to allow page to render
      const timer = setTimeout(() => setIsActive(true), 1000);
      return () => clearTimeout(timer);
    }
  }, [tourId]);

  // Update target element position
  useEffect(() => {
    if (!isActive) return;

    const updatePosition = () => {
      const step = steps[currentStep];
      if (!step) return;

      const element = document.querySelector(step.target);
      if (element) {
        const rect = element.getBoundingClientRect();
        setTargetRect(rect);

        // Scroll element into view if needed
        element.scrollIntoView({ behavior: 'smooth', block: 'center' });
      } else {
        setTargetRect(null);
      }
    };

    updatePosition();
    window.addEventListener('resize', updatePosition);
    window.addEventListener('scroll', updatePosition);

    return () => {
      window.removeEventListener('resize', updatePosition);
      window.removeEventListener('scroll', updatePosition);
    };
  }, [isActive, currentStep, steps]);

  const markComplete = useCallback(() => {
    const completed = localStorage.getItem(TOUR_STORAGE_KEY);
    const completedTours = completed ? JSON.parse(completed) : [];
    if (!completedTours.includes(tourId)) {
      completedTours.push(tourId);
      localStorage.setItem(TOUR_STORAGE_KEY, JSON.stringify(completedTours));
    }
  }, [tourId]);

  const handleNext = () => {
    if (currentStep < steps.length - 1) {
      setCurrentStep(currentStep + 1);
    } else {
      handleComplete();
    }
  };

  const handlePrev = () => {
    if (currentStep > 0) {
      setCurrentStep(currentStep - 1);
    }
  };

  const handleComplete = () => {
    markComplete();
    setIsActive(false);
    setCurrentStep(0);
    onComplete?.();
  };

  const handleSkip = () => {
    markComplete();
    setIsActive(false);
    setCurrentStep(0);
    onSkip?.();
  };

  if (!isActive || steps.length === 0) return null;

  const step = steps[currentStep];
  const isLastStep = currentStep === steps.length - 1;
  const isFirstStep = currentStep === 0;

  // Calculate tooltip position
  const getTooltipStyle = (): React.CSSProperties => {
    if (!targetRect) {
      return {
        position: 'fixed',
        top: '50%',
        left: '50%',
        transform: 'translate(-50%, -50%)',
      };
    }

    const padding = 16;
    const tooltipWidth = 320;
    const tooltipHeight = 180;
    const placement = step.placement || 'bottom';

    let top: number;
    let left: number;

    switch (placement) {
      case 'top':
        top = targetRect.top - tooltipHeight - padding;
        left = targetRect.left + targetRect.width / 2 - tooltipWidth / 2;
        break;
      case 'bottom':
        top = targetRect.bottom + padding;
        left = targetRect.left + targetRect.width / 2 - tooltipWidth / 2;
        break;
      case 'left':
        top = targetRect.top + targetRect.height / 2 - tooltipHeight / 2;
        left = targetRect.left - tooltipWidth - padding;
        break;
      case 'right':
        top = targetRect.top + targetRect.height / 2 - tooltipHeight / 2;
        left = targetRect.right + padding;
        break;
      default:
        top = targetRect.bottom + padding;
        left = targetRect.left + targetRect.width / 2 - tooltipWidth / 2;
    }

    // Keep tooltip in viewport
    top = Math.max(padding, Math.min(top, window.innerHeight - tooltipHeight - padding));
    left = Math.max(padding, Math.min(left, window.innerWidth - tooltipWidth - padding));

    return {
      position: 'fixed',
      top: `${top}px`,
      left: `${left}px`,
      width: `${tooltipWidth}px`,
    };
  };

  return (
    <>
      {/* Overlay */}
      <div className="fixed inset-0 z-[9998] pointer-events-none">
        {/* Dark overlay with cutout for target element */}
        <svg className="absolute inset-0 w-full h-full">
          <defs>
            <mask id="tour-mask">
              <rect x="0" y="0" width="100%" height="100%" fill="white" />
              {targetRect && (
                <rect
                  x={targetRect.left - 8}
                  y={targetRect.top - 8}
                  width={targetRect.width + 16}
                  height={targetRect.height + 16}
                  rx="8"
                  fill="black"
                />
              )}
            </mask>
          </defs>
          <rect
            x="0"
            y="0"
            width="100%"
            height="100%"
            fill="rgba(0, 0, 0, 0.75)"
            mask="url(#tour-mask)"
          />
        </svg>

        {/* Highlight border around target */}
        {targetRect && (
          <div
            className="absolute border-2 border-primary rounded-lg animate-pulse pointer-events-none"
            style={{
              top: targetRect.top - 8,
              left: targetRect.left - 8,
              width: targetRect.width + 16,
              height: targetRect.height + 16,
            }}
          />
        )}
      </div>

      {/* Tooltip */}
      <div
        className="fixed z-[9999] bg-card border rounded-lg shadow-2xl p-4 animate-fade-in"
        style={getTooltipStyle()}
      >
        {/* Close button */}
        <button
          onClick={handleSkip}
          className="absolute top-2 right-2 text-muted-foreground hover:text-foreground transition-colors"
          aria-label="Skip tour"
        >
          <X className="h-4 w-4" />
        </button>

        {/* Step indicator */}
        <div className="flex items-center gap-1 mb-3">
          {steps.map((_, index) => (
            <div
              key={index}
              className={cn(
                'h-1.5 rounded-full transition-all',
                index === currentStep
                  ? 'w-6 bg-primary'
                  : index < currentStep
                  ? 'w-1.5 bg-primary/50'
                  : 'w-1.5 bg-muted'
              )}
            />
          ))}
        </div>

        {/* Content */}
        <h3 className="font-semibold text-lg mb-2">{step.title}</h3>
        <p className="text-sm text-muted-foreground mb-4">{step.content}</p>

        {/* Navigation */}
        <div className="flex items-center justify-between">
          <Button
            variant="ghost"
            size="sm"
            onClick={handlePrev}
            disabled={isFirstStep}
            className={cn(isFirstStep && 'invisible')}
          >
            <ChevronLeft className="h-4 w-4 mr-1" />
            Back
          </Button>

          <span className="text-xs text-muted-foreground">
            {currentStep + 1} of {steps.length}
          </span>

          <Button size="sm" onClick={handleNext}>
            {isLastStep ? 'Finish' : 'Next'}
            {!isLastStep && <ChevronRight className="h-4 w-4 ml-1" />}
          </Button>
        </div>
      </div>
    </>
  );
}

// Hook to manually trigger tour
export function useTour(tourId: string) {
  const resetTour = useCallback(() => {
    const completed = localStorage.getItem(TOUR_STORAGE_KEY);
    const completedTours = completed ? JSON.parse(completed) : [];
    const filtered = completedTours.filter((id: string) => id !== tourId);
    localStorage.setItem(TOUR_STORAGE_KEY, JSON.stringify(filtered));
    // Force re-render by dispatching storage event
    window.dispatchEvent(new Event('storage'));
    // Reload to trigger tour
    window.location.reload();
  }, [tourId]);

  const isTourCompleted = useCallback(() => {
    const completed = localStorage.getItem(TOUR_STORAGE_KEY);
    const completedTours = completed ? JSON.parse(completed) : [];
    return completedTours.includes(tourId);
  }, [tourId]);

  return { resetTour, isTourCompleted };
}

// Help button component to restart tour
interface TourHelpButtonProps {
  tourId: string;
  className?: string;
}

export function TourHelpButton({ tourId, className }: TourHelpButtonProps) {
  const { resetTour } = useTour(tourId);

  return (
    <Button
      variant="ghost"
      size="sm"
      onClick={resetTour}
      className={cn('gap-2', className)}
      title="Start guided tour"
    >
      <HelpCircle className="h-4 w-4" />
      <span className="hidden sm:inline">Take a Tour</span>
    </Button>
  );
}
