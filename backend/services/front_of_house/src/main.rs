// use axum::{Router, routing::get};
// use tokio::net::TcpListener;

// async fn health() -> &'static str {"ok"}
 
// #[tokio::main]
// async fn main() -> Result<(), Box<dyn std::error::Error>> {

//     let app = Router::new().route("/health", get(health));

//     let listener = TcpListener::bind("0.0.0.0:8000").await?;

//     axum::serve(listener, app).await?;

//     Ok(())

// }

use std::ops::Add;
use std::thread::{self,};
use std::sync::{Mutex, Arc};

fn main(){
    let counter = Arc::new(Mutex::new(0));

    let mut handles = Vec::new();

    for _ in 0..5{
        // clone the mutex
        // this ensures that the different threads created will have access to the ocunter value
        // i am shadowing that's why  used the let command here
        let counter2 = Arc::clone(&counter);

        let handle = thread::spawn(move || {

            for _ in 0..1000{
                // this locks the mutex. so the thread here acquires the lock
                // and the mutex guard exposes the value in the mutex
                let mut count = counter2.lock().unwrap();
                
                
                // so this dereferences the variable
                // count is a mutex guard which can be thought of as a temporary place for the value stored 
                // in arc and the mutex
                *count +=1;  

                // println!("{:?}", &count);              
            }
        });
        handles.push(handle);
    }

    for handle in handles{
        // this makes sure that the threads all finish thier work before the main thread is exited
        handle.join().unwrap();
    }

    let final_results = counter.lock().unwrap();

    println!("{}", final_results);

}