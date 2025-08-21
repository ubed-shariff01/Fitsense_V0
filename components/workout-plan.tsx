"use client"

import { useEffect, useState } from "react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Progress } from "@/components/ui/progress"
import { Activity, FlameIcon as Fire, Play, CheckCircle, Timer } from "lucide-react"

export default function WorkoutPlan() {
  const [workoutPlan, setWorkoutPlan] = useState<any>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [currentExercise, setCurrentExercise] = useState(0)
  const [isWorkoutActive, setIsWorkoutActive] = useState(false)
  const [completedExercises, setCompletedExercises] = useState<number[]>([])

  useEffect(() => {
    const fetchWorkoutPlan = async () => {
      setLoading(true)
      setError(null)
      try {
        const res = await fetch("/api/workout-plan", {
          method: "GET",
          credentials: "include"
        })
        const data = await res.json()
        if (!data.success) throw new Error(data.message || "Failed to fetch workout plan")
        setWorkoutPlan({
          name: data.workout.name,
          duration: data.workout.total_duration,
          estimatedCalories: data.workout.total_calories,
          difficulty: "Intermediate", // You can adjust this if backend provides
          exercises: data.workout.exercises,
        })
      } catch (err: any) {
        setError(err.message)
      } finally {
        setLoading(false)
      }
    }
    fetchWorkoutPlan()
  }, [])

  const totalExercises = workoutPlan?.exercises?.length || 0
  const progressPercentage = totalExercises ? (completedExercises.length / totalExercises) * 100 : 0

  const completeExercise = (index: number) => {
    if (!completedExercises.includes(index)) {
      setCompletedExercises([...completedExercises, index])
    }
  }

  const startWorkout = () => {
    setIsWorkoutActive(true)
    setCurrentExercise(0)
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <span className="text-lg text-gray-500">Loading your workout plan...</span>
      </div>
    )
  }
  if (error) {
    return (
      <div className="flex items-center justify-center h-64">
        <span className="text-lg text-red-500">{error}</span>
      </div>
    )
  }
  if (!workoutPlan) {
    return (
      <div className="flex items-center justify-center h-64">
        <span className="text-lg text-gray-500">No workout plan found. Complete your profile to generate one.</span>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      {/* Workout Summary */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Activity className="h-5 w-5" />
            {workoutPlan.name}
          </CardTitle>
          <CardDescription>AI-customized workout based on your fitness level and available time</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid md:grid-cols-4 gap-4 mb-4">
            <div className="text-center">
              <div className="text-2xl font-bold text-blue-600">{workoutPlan.duration}</div>
              <div className="text-sm text-gray-600">Minutes</div>
            </div>
            <div className="text-center">
              <div className="text-2xl font-bold text-red-600">{workoutPlan.estimatedCalories}</div>
              <div className="text-sm text-gray-600">Calories</div>
            </div>
            <div className="text-center">
              <div className="text-2xl font-bold text-green-600">{totalExercises}</div>
              <div className="text-sm text-gray-600">Exercises</div>
            </div>
            <div className="text-center">
              <Badge variant="outline" className="text-lg px-3 py-1">
                {workoutPlan.difficulty}
              </Badge>
            </div>
          </div>

          {isWorkoutActive && (
            <div className="mb-4">
              <div className="flex items-center justify-between mb-2">
                <span className="text-sm font-medium">Workout Progress</span>
                <span className="text-sm text-gray-600">
                  {completedExercises.length}/{totalExercises} completed
                </span>
              </div>
              <Progress value={progressPercentage} className="h-2" />
            </div>
          )}

          <div className="flex gap-4">
            {!isWorkoutActive ? (
              <Button onClick={startWorkout} className="flex-1">
                <Play className="h-4 w-4 mr-2" />
                Start Workout
              </Button>
            ) : (
              <Button variant="outline" onClick={() => setIsWorkoutActive(false)} className="flex-1">
                End Workout
              </Button>
            )}
            <Button variant="outline" className="flex-1 bg-transparent">
              Customize Workout
            </Button>
          </div>
        </CardContent>
      </Card>

      {/* Exercise List */}
      <div className="space-y-4">
        {workoutPlan.exercises.map((exercise: any, index: number) => (
          <Card
            key={index}
            className={`${isWorkoutActive && currentExercise === index
                ? "ring-2 ring-blue-500 bg-blue-50"
                : completedExercises.includes(index)
                  ? "bg-green-50 border-green-200"
                  : ""
              }`}
          >
            <CardHeader>
              <div className="flex items-center justify-between">
                <CardTitle className="flex items-center gap-2">
                  {completedExercises.includes(index) ? (
                    <CheckCircle className="h-5 w-5 text-green-600" />
                  ) : (
                    <div className="h-5 w-5 rounded-full border-2 border-gray-300 flex items-center justify-center text-xs font-bold">
                      {index + 1}
                    </div>
                  )}
                  {exercise.name}
                </CardTitle>
                <div className="flex items-center gap-2">
                  <Badge variant="outline" className="flex items-center gap-1">
                    <Timer className="h-3 w-3" />
                    {exercise.duration} min
                  </Badge>
                  <Badge variant="outline" className="flex items-center gap-1">
                    <Fire className="h-3 w-3" />
                    {exercise.calories} cal
                  </Badge>
                </div>
              </div>
            </CardHeader>
            <CardContent>
              <div className="space-y-3">
                <div className="flex items-center gap-4">
                  <div className="text-sm">
                    <span className="font-medium">Sets:</span> {exercise.sets}
                  </div>
                  <div className="text-sm">
                    <span className="font-medium">Reps:</span> {exercise.reps}
                  </div>
                </div>

                <div className="text-sm text-gray-600">
                  <span className="font-medium">Instructions:</span> {exercise.instructions}
                </div>

                <div className="flex flex-wrap gap-1">
                  {exercise.muscleGroups?.map((muscle: any, muscleIndex: number) => (
                    <Badge key={muscleIndex} variant="secondary" className="text-xs">
                      {muscle}
                    </Badge>
                  ))}
                </div>

                {isWorkoutActive && (
                  <div className="flex gap-2 pt-2">
                    <Button
                      size="sm"
                      onClick={() => completeExercise(index)}
                      disabled={completedExercises.includes(index)}
                    >
                      {completedExercises.includes(index) ? "Completed" : "Mark Complete"}
                    </Button>
                    <Button size="sm" variant="outline" onClick={() => setCurrentExercise(index)}>
                      Focus
                    </Button>
                  </div>
                )}
              </div>
            </CardContent>
          </Card>
        ))}
      </div>
    </div>
  )
}
