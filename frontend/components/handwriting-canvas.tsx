"use client"

import type React from "react"
import { useRef, useState, useEffect } from "react"
import { Button } from "@/components/ui/button"

interface PredictionResponse {
  prediction: number
  confidence: number
  probabilities: number
}

function canvasToBase64(canvas: HTMLCanvasElement, mime = "image/png", quality?: number) {
  const w = canvas.width, h = canvas.height;
  const tmp = document.createElement("canvas");
  tmp.width = w; tmp.height = h;
  const ctx = tmp.getContext("2d")!;
  ctx.fillStyle = "#fff";
  ctx.fillRect(0, 0, w, h);
  ctx.drawImage(canvas, 0, 0);
  return tmp.toDataURL(mime, quality);
}

function resetCanvas(canvasRef: React.RefObject<HTMLCanvasElement | null>) {
  const canvas = canvasRef.current
  if (!canvas) return

  const ctx = canvas.getContext("2d")
  if (!ctx) return

  ctx.fillStyle = "#000000"
  ctx.fillRect(0, 0, 280, 280)
  ctx.strokeStyle = "#ffffff"
  ctx.lineWidth = 14
  ctx.lineCap = "round"
  ctx.lineJoin = "round"
}

export function HandwritingCanvas() {
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const [isDrawing, setIsDrawing] = useState(false)
  const [isEmpty, setIsEmpty] = useState(true)
  const [isLoading, setIsLoading] = useState(false)
  const [prediction, setPrediction] = useState<PredictionResponse | null>(null)
  const [barHeights, setBarHeights] = useState<number[]>(Array(10).fill(0))

  const CONFIDENCE_THRESHOLD = 0.5

  useEffect(() => {
    resetCanvas(canvasRef)
    
  }, [])

  // Animate bars during loading
  useEffect(() => {
    if (!isLoading) {
      setBarHeights(Array(10).fill(0))
      return
    }

    const interval = setInterval(() => {
      setBarHeights(
        Array(10)
          .fill(0)
          .map(() => Math.random() * 100),
      )
    }, 120)

    return () => clearInterval(interval)
  }, [isLoading])

  const startDrawing = (e: React.MouseEvent<HTMLCanvasElement>) => {
    const canvas = canvasRef.current
    if (!canvas) return

    const rect = canvas.getBoundingClientRect()
    const x = e.clientX - rect.left
    const y = e.clientY - rect.top

    const ctx = canvas.getContext("2d")
    if (!ctx) return

    ctx.beginPath()
    ctx.moveTo(x, y)
    setIsDrawing(true)
    setIsEmpty(false)
    setPrediction(null) // Clear previous result when starting new drawing
  }

  const draw = (e: React.MouseEvent<HTMLCanvasElement>) => {
    if (!isDrawing) return

    const canvas = canvasRef.current
    if (!canvas) return

    const rect = canvas.getBoundingClientRect()
    const x = e.clientX - rect.left
    const y = e.clientY - rect.top

    const ctx = canvas.getContext("2d")
    if (!ctx) return

    ctx.lineTo(x, y)
    ctx.stroke()
  }

  const stopDrawing = () => {
    setIsDrawing(false)
  }

  const handlePredict = async () => {
    const canvas = canvasRef.current
    if (!canvas) return

    setIsLoading(true)
    setPrediction(null)

    try {
      const dataUrl = canvas.toDataURL("image/png")
      console.log("dataURL = ",dataUrl);
      


      const response = await fetch("http://127.0.0.1:8000/predict", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ image_base64: dataUrl }),
      })

      if (!response.ok) {
        throw new Error("Prediction failed")
      }

      const data: PredictionResponse = await response.json()
      console.log("data: ", data);
      
      // Simulate processing time for better UX
      await new Promise((resolve) => setTimeout(resolve, 800))

      setPrediction(data)
    } catch (error) {
      console.error("Error:", error)
    } finally {
      setIsLoading(false)
    }
  }

  // Download huidige tekening als 28x28 PNG
  const handleDownload28x28 = () => {
    const src = canvasRef.current
    if (!src) return

    const size = 28
    const tmp = document.createElement("canvas")
    tmp.width = size
    tmp.height = size
    const ctx = tmp.getContext("2d")!
    // behoud scherpe randen bij downscalen
    ctx.imageSmoothingEnabled = false
    // achtergrond zwart (past bij huidige canvas)
    ctx.fillStyle = "#000"
    ctx.fillRect(0, 0, size, size)
    // schaal 280->28 (of gebruik src.width/src.height)
    ctx.drawImage(src, 0, 0, src.width, src.height, 0, 0, size, size)

    tmp.toBlob((blob) => {
      if (!blob) return
      const url = URL.createObjectURL(blob)
      const a = document.createElement("a")
      a.href = url
      a.download = "digit-28x28.png"
      document.body.appendChild(a)
      a.click()
      a.remove()
      URL.revokeObjectURL(url)
    }, "image/png")

    resetCanvas(canvasRef)
  }

  const getActiveNode = () => {
    if (!prediction) return null
    if (prediction.confidence < CONFIDENCE_THRESHOLD) return "?"
    return prediction.prediction
  }

  const activeNode = getActiveNode()

  return (
    <div className="flex flex-col items-center gap-8 w-full max-w-md mx-auto">
      <div className="flex items-center justify-center gap-2 w-full">
        {[0, 1, 2, 3, 4, 5, 6, 7, 8, 9, "?"].map((digit) => (
          <div
            key={digit}
            className={`
              w-9 h-9 flex items-center justify-center
              font-mono text-sm font-bold
              border-2 transition-all duration-200
              ${
                activeNode === digit
                  ? "bg-white text-black border-white"
                  : "bg-transparent text-zinc-600 border-zinc-700"
              }
            `}
          >
            {digit}
          </div>
        ))}
      </div>

      {/* 2. Drawing Canvas */}
      <div className="relative">
        <canvas
          ref={canvasRef}
          width={280}
          height={280}
          onMouseDown={startDrawing}
          onMouseMove={draw}
          onMouseUp={stopDrawing}
          onMouseLeave={stopDrawing}
          className="border-2 border-zinc-700 cursor-crosshair bg-black"
        />
        {isEmpty && (
          <div className="absolute inset-0 flex items-center justify-center pointer-events-none">
            <span className="font-mono text-sm text-zinc-600">Draw a digit (0–9)</span>
          </div>
        )}
      </div>

      {/* 3. Predict Button */}
      <Button
        onClick={handlePredict}
        disabled={isEmpty || isLoading}
        size="lg"
        className="w-full font-mono text-base bg-white text-black hover:bg-zinc-200 disabled:opacity-40 disabled:cursor-not-allowed h-12"
      >
        {isLoading ? "Thinking…" : "Predict"}
      </Button>

      {/* Nieuwe knop: save als 28x28 PNG */}
      <Button
        onClick={() => resetCanvas(canvasRef)}
        variant="outline"
        className="w-full font-mono h-12"
      >
        Clear Canvas
      </Button>

      <Button
        onClick={handleDownload28x28}
        variant="outline"
        className="w-full font-mono h-12"
      >
        Save 28×28 PNG
      </Button>

      {/* 4. Neural Activity Indicator */}
      {isLoading && (
        <div className="flex items-end justify-center gap-2 h-24 w-full">
          {barHeights.map((height, index) => (
            <div
              key={index}
              className="w-6 bg-white transition-all duration-100 ease-linear"
              style={{ height: `${height}%` }}
            />
          ))}
        </div>
      )}

      {!isLoading && prediction !== null && (
        <div className="flex flex-col items-center gap-1 py-4">
          <div className="font-mono text-sm text-zinc-400">
            {prediction.confidence >= CONFIDENCE_THRESHOLD
              ? `${Math.round(prediction.confidence * 100)}% confident`
              : "Low confidence"}
          </div>
        </div>
      )}
    </div>
  )
}
